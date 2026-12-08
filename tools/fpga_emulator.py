# /// script
# requires-python = ">=3.12"
# dependencies = ["pyserial>=3.5"]
# ///
"""Emula a central (Basys 3) num adaptador USB-serial ligado à UART2 da ESP32 (FT-009).

Ligação (adaptador em 3,3 V!): TXD → GPIO 16, RXD → GPIO 17, GND → GND. A ESP32 precisa do
firmware `release` (origem FPGA). Exemplos:

  uv run tools/fpga_emulator.py --port COM4                 # console interativo (digite help)
  uv run tools/fpga_emulator.py --port COM4 --run "wait 3; press 1; wait 2"

Comandos:
  press <1-4>            zona -> AL_NORMAL
  fault <1-4> on|off     falha da zona (F_Z)
  arm | disarm           central ARMADA/VIGIA ou DESARMADA/MONITORA
  test on|off            bit de teste do STATE (padrão: on, para não poluir as estatísticas)
  reply accept|refuse|noack   resposta aos CMD (noack: não confirma, para ver a retransmissão)
  mute | unmute          para/volta a mandar quadros (enlace parado na ESP32)
  wait <s>               espera, mostrando o que chega da ESP32
  status | help | quit
"""

import argparse
import copy
import shlex
import sys
import time
from pathlib import Path

import serial

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fpga_protocol as proto  # noqa: E402  (referência do contrato, mesma pasta)

STATE_PERIOD_S = 1.0
REMEMBERED_TAGS = 4  # contrato §3.2: o FPGA lembra as 4 últimas etiquetas


class Emulator:
    def __init__(self, port: str) -> None:
        self.uart = serial.Serial(port, 115200, timeout=0)
        self.report = {"central_state": "ARMADA", "degraded": False, "test": True,
                       "zones": [proto.zone("VIGIA") for _ in range(4)]}
        self.seq = 0
        self.reply = "accept"
        self.muted = False
        self.last_state_at = 0.0
        self.results: dict[int, bytes] = {}  # etiqueta → CMD_RESULT já enviado
        self.buffer = bytearray()
        self.started = time.monotonic()

    def log(self, text: str) -> None:
        print(f"  [{time.monotonic() - self.started:7.3f}s] {text}")

    def send(self, data: bytes, what: str) -> None:
        if self.muted:
            return
        self.uart.write(data)
        self.log(f"-> {what}: {proto.hexs(data)}")

    def send_state(self, why: str) -> None:
        self.seq = (self.seq + 1) % 256
        self.send(proto.frame(proto.STATE, proto.state_payload(self.report, self.seq)),
                  f"STATE ({why})")
        self.last_state_at = time.monotonic()

    def change(self, mutate) -> None:
        mutate(self.report)
        self.report["degraded"] = any(z["deg"] or z["fault"] or z["state"] == "ISOLADA"
                                      for z in self.report["zones"])
        self.send_state("mudança")

    def set_central(self, central: str) -> None:
        rest = "VIGIA" if central == "ARMADA" else "MONITORA"
        self.change(lambda r: r.update(central_state=central,
                                       zones=[proto.zone(rest) for _ in range(4)]))

    # --- recepção ----------------------------------------------------------------------------
    def poll(self) -> None:
        if time.monotonic() - self.last_state_at >= STATE_PERIOD_S:
            self.send_state("periódico")
        self.buffer += self.uart.read(256)
        while True:
            start = self.buffer.find(proto.SYNC)
            if start < 0:
                self.buffer.clear()
                return
            del self.buffer[:start]
            if len(self.buffer) < 3:
                return
            length = self.buffer[2]
            if length > proto.MAX_PAYLOAD:
                del self.buffer[:1]
                continue
            if len(self.buffer) < 4 + length:
                return
            raw = bytes(self.buffer[:4 + length])
            if proto.crc8(raw[1:-1]) != raw[-1]:
                self.log(f"<- CRC errado: {proto.hexs(raw)}")
                del self.buffer[:1]
                continue
            del self.buffer[:4 + length]
            self.handle(raw[1], raw[3:-1], raw)

    def handle(self, kind: int, payload: bytes, raw: bytes) -> None:
        if kind == proto.STATE_REQUEST:
            self.log(f"<- STATE_REQUEST {proto.hexs(raw)}")
            self.send_state("pedido")
        elif kind == proto.CMD and len(payload) == 2:
            tag, command = payload[0], "ARM" if payload[1] == 0 else "DISARM"
            self.log(f"<- CMD {command} etiqueta={tag} {proto.hexs(raw)}")
            if self.reply == "noack":
                return
            self.send(proto.frame(proto.CMD_ACK, bytes([tag])), f"CMD_ACK {tag}")
            if tag in self.results:  # invariante 4: repetido não executa de novo
                self.send(self.results[tag], f"CMD_RESULT {tag} (repetido)")
                return
            if self.reply == "accept":
                self.set_central("ARMADA" if command == "ARM" else "DESARMADA")
                outcome, reason = 1, 0
            else:
                outcome, reason = 2, 2
            result = proto.frame(proto.CMD_RESULT, bytes([
                tag, outcome, reason, proto.CENTRAL.index(self.report["central_state"])]))
            self.results = dict(list(self.results.items())[-(REMEMBERED_TAGS - 1):])
            self.results[tag] = result
            self.send(result, f"CMD_RESULT {tag} {proto.OUTCOME[outcome]}")
        else:
            self.log(f"<- quadro inesperado {proto.hexs(raw)}")

    def wait(self, seconds: float) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.poll()
            time.sleep(0.005)


def zone_index(text: str) -> int:
    zone = int(text)
    if not 1 <= zone <= 4:
        raise ValueError(zone)
    return zone - 1


def execute(emu: Emulator, line: str) -> bool:
    args = shlex.split(line)
    if not args:
        return True
    cmd, rest = args[0].lower(), args[1:]
    try:
        match cmd:
            case "press":
                i = zone_index(rest[0])
                emu.change(lambda r: r["zones"].__setitem__(i, proto.zone("AL_NORMAL", al=True)))
            case "fault" if rest[1] in ("on", "off"):
                i = zone_index(rest[0])
                emu.change(lambda r: r["zones"][i].update(fault=rest[1] == "on"))
            case "arm" | "disarm":
                emu.set_central("ARMADA" if cmd == "arm" else "DESARMADA")
            case "test" if rest[0] in ("on", "off"):
                emu.change(lambda r: r.update(test=rest[0] == "on"))
            case "reply" if rest[0] in ("accept", "refuse", "noack"):
                emu.reply = rest[0]
                emu.log(f"respostas: {rest[0]}")
            case "mute" | "unmute":
                emu.muted = cmd == "mute"
                emu.log("mudo" if emu.muted else "voltou a falar")
            case "wait":
                emu.wait(float(rest[0]))
            case "status":
                print(copy.deepcopy(emu.report))
            case "help":
                print(__doc__)
            case "quit" | "exit":
                return False
            case _:
                print(f"  comando inválido: {line!r}")
    except (IndexError, ValueError):
        print(f"  argumentos inválidos: {line!r}")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Emulador da Basys 3 (protocolo UART v1)")
    parser.add_argument("--port", required=True)
    parser.add_argument("--run", help='comandos separados por ";" (modo não interativo)')
    args = parser.parse_args()
    emu = Emulator(args.port)
    if args.run:
        for line in args.run.split(";"):
            print(f"> {line.strip()}")
            if not execute(emu, line):
                break
            emu.wait(0.05)
        return 0
    print("Emulador da FPGA. Digite help.")
    while True:
        emu.wait(0.2)
        try:
            line = input("fpga> ")
        except EOFError:
            return 0
        if not execute(emu, line):
            return 0


if __name__ == "__main__":
    sys.exit(main())
