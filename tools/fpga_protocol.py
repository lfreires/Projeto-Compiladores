# /// script
# requires-python = ">=3.12"
# ///
"""Referência do protocolo UART FPGA ↔ ESP32 (contracts/fpga/README.md) e gerador de vetores.

Implementação independente do firmware, em Python simples, para conferir o lado C++ (testes
nativos) e, na Etapa 2, a bancada de testes do VHDL. Gera contracts/fpga/test-vectors.json:

  uv run tools/fpga_protocol.py          # regrava os vetores
  uv run tools/fpga_protocol.py --check  # falha se o arquivo versionado estiver diferente
"""

import argparse
import json
import sys
from pathlib import Path

VECTORS = Path(__file__).resolve().parents[1] / "contracts" / "fpga" / "test-vectors.json"

SYNC = 0xA5
MAX_PAYLOAD = 16
STATE, CMD_ACK, CMD_RESULT = 0x01, 0x02, 0x03  # FPGA → ESP
CMD, STATE_REQUEST = 0x81, 0x82  # ESP → FPGA
PROTOCOL_VERSION = 1

CENTRAL = ["DESARMADA", "ARMADA", "ATRASO", "DISPARO"]
ZONE = ["ISOLADA", "MONITORA", "VIGIA", "CONFIRMA", "AL_NORMAL", "AL_DEG"]
OUTCOME = {1: "CONFIRMED", 2: "REFUSED"}
REASON = {0: None, 1: "already_in_state", 2: "not_allowed", 3: "busy"}
COMMAND = {"ARM": 0, "DISARM": 1}


def crc8(data: bytes) -> int:
    """CRC-8/SMBUS: polinômio 0x07, valor inicial 0x00, sem reflexão, sem XOR final."""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def frame(kind: int, payload: bytes = b"") -> bytes:
    assert len(payload) <= MAX_PAYLOAD
    body = bytes([kind, len(payload)]) + payload
    return bytes([SYNC]) + body + bytes([crc8(body)])


def nibbles(bits: list[bool]) -> int:
    return sum(1 << i for i, bit in enumerate(bits) if bit)


def state_payload(report: dict, seq: int) -> bytes:
    zones = report["zones"]
    codes = [ZONE.index(z["state"]) for z in zones]
    sensors = {}
    for key in ("a", "b"):
        valid = [z["sensors"] is not None and z["sensors"][key] is not None for z in zones]
        value = [bool(valid[i] and zones[i]["sensors"][key]) for i in range(4)]
        sensors[key] = nibbles(valid) | nibbles(value) << 4
    return bytes([
        PROTOCOL_VERSION,
        CENTRAL.index(report["central_state"]) | report["degraded"] << 2 | report["test"] << 3,
        codes[0] | codes[1] << 4,
        codes[2] | codes[3] << 4,
        nibbles([z["al"] for z in zones]) | nibbles([z["deg"] for z in zones]) << 4,
        nibbles([z["fault"] for z in zones]),
        sensors["a"],
        sensors["b"],
        seq,
    ])


def zone(state: str, al=False, deg=False, fault=False, sensors=None) -> dict:
    return {"state": state, "al": al, "deg": deg, "fault": fault, "sensors": sensors}


def hexs(data: bytes) -> str:
    return data.hex(" ").upper()


def build_vectors() -> dict:
    armed = {"central_state": "ARMADA", "degraded": False, "test": False,
             "zones": [zone("VIGIA") for _ in range(4)]}
    alarm = {"central_state": "DISPARO", "degraded": True, "test": True, "zones": [
        zone("AL_NORMAL", al=True, sensors={"a": True, "b": True}),
        zone("CONFIRMA", al=True, sensors={"a": True, "b": False}),
        zone("ISOLADA", deg=True, fault=True),
        zone("AL_DEG", al=True, deg=True, sensors={"a": None, "b": True})]}
    disarmed = {"central_state": "DESARMADA", "degraded": False, "test": False,
                "zones": [zone("MONITORA") for _ in range(4)]}
    state_armed = frame(STATE, state_payload(armed, 7))
    state_alarm = frame(STATE, state_payload(alarm, 200))
    ack = frame(CMD_ACK, bytes([42]))
    broken = bytearray(state_armed)
    broken[-1] ^= 0xFF

    return {
        "comment": "Gerado por tools/fpga_protocol.py. Não editar à mão.",
        "crc": [{"hex": hexs(b"123456789"), "crc8": "F4"},
                {"hex": hexs(bytes([STATE, 0])), "crc8": f"{crc8(bytes([STATE, 0])):02X}"}],
        "fpga_to_esp": [
            {"name": "state_armed", "hex": hexs(state_armed), "type": "STATE",
             "report": armed, "seq": 7},
            {"name": "state_alarm_degraded_test", "hex": hexs(state_alarm), "type": "STATE",
             "report": alarm, "seq": 200},
            {"name": "state_disarmed", "hex": hexs(frame(STATE, state_payload(disarmed, 0))),
             "type": "STATE", "report": disarmed, "seq": 0},
            {"name": "cmd_ack", "hex": hexs(ack), "type": "CMD_ACK", "tag": 42},
            {"name": "cmd_result_confirmed",
             "hex": hexs(frame(CMD_RESULT, bytes([42, 1, 0, CENTRAL.index("DESARMADA")]))),
             "type": "CMD_RESULT", "tag": 42, "outcome": "CONFIRMED", "reason": None,
             "central_state": "DESARMADA"},
            {"name": "cmd_result_refused",
             "hex": hexs(frame(CMD_RESULT, bytes([43, 2, 2, CENTRAL.index("DISPARO")]))),
             "type": "CMD_RESULT", "tag": 43, "outcome": "REFUSED", "reason": "not_allowed",
             "central_state": "DISPARO"},
        ],
        "esp_to_fpga": [
            {"name": "cmd_arm", "hex": hexs(frame(CMD, bytes([1, COMMAND["ARM"]]))),
             "tag": 1, "command": "ARM"},
            {"name": "cmd_disarm", "hex": hexs(frame(CMD, bytes([255, COMMAND["DISARM"]]))),
             "tag": 255, "command": "DISARM"},
            {"name": "state_request", "hex": hexs(frame(STATE_REQUEST))},
        ],
        # Fluxos de bytes: o receptor precisa achar exatamente estes quadros válidos, nesta ordem.
        "streams": [
            {"name": "garbage_before_frame", "hex": hexs(b"\x00\xff\x13" + state_armed),
             "frames": [hexs(state_armed)], "crc_errors": 0},
            {"name": "two_frames_back_to_back", "hex": hexs(state_armed + ack),
             "frames": [hexs(state_armed), hexs(ack)], "crc_errors": 0},
            {"name": "bad_crc_then_good", "hex": hexs(bytes(broken) + state_alarm),
             "frames": [hexs(state_alarm)], "crc_errors": 1},
            {"name": "sync_byte_inside_payload",
             "hex": hexs(frame(CMD_ACK, bytes([SYNC])) + ack),
             "frames": [hexs(frame(CMD_ACK, bytes([SYNC]))), hexs(ack)], "crc_errors": 0},
            {"name": "length_too_big_is_skipped",
             "hex": hexs(bytes([SYNC, STATE, MAX_PAYLOAD + 1]) + ack),
             "frames": [hexs(ack)], "crc_errors": 0},
        ],
        "invalid_payloads": [
            {"name": "unknown_version", "hex": hexs(frame(STATE, bytes([2]) +
                                                     state_payload(armed, 1)[1:]))},
            {"name": "zone_code_out_of_range",
             "hex": hexs(frame(STATE, state_payload(armed, 1)[:2] + bytes([0x06]) +
                               state_payload(armed, 1)[3:]))},
            {"name": "state_wrong_length", "hex": hexs(frame(STATE, state_payload(armed, 1)[:8]))},
            {"name": "result_unknown_outcome", "hex": hexs(frame(CMD_RESULT, bytes([1, 9, 0, 1])))},
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    text = json.dumps(build_vectors(), indent=2, ensure_ascii=False) + "\n"
    if args.check:
        same = VECTORS.exists() and VECTORS.read_text(encoding="utf-8") == text
        print("vetores em dia" if same else "vetores desatualizados: rode sem --check")
        return 0 if same else 1
    VECTORS.write_text(text, encoding="utf-8", newline="\n")
    print(f"gravado {VECTORS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
