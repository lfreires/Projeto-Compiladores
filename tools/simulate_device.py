# /// script
# requires-python = ">=3.11"
# dependencies = ["paho-mqtt>=2.1"]
# ///
"""Simulador de gateway: publica mensagens do contrato MQTT v1 como `central-sim`.

Serve para testar backend e painel sem a ESP32. É um REPRODUTOR DE CENÁRIOS, igual ao Debug
Source do firmware: cada comando injeta um retrato pronto; nada é calculado a partir das regras
da central (regra R1 de docs/engineering/ENGINEERING_GUIDELINES.md).
Cada execução equivale a um boot (novo `boot_id`).

Uso:
  uv run tools/simulate_device.py                         # console interativo
  uv run tools/simulate_device.py --run "press 1; wait 1; press 2; disarm"
  uv run tools/simulate_device.py --nuvem                 # broker da GCP (infra/gcp, FT-008)

Comandos (mesmos nomes do console do firmware, FT-001):
  press <n>              zona n -> AL_NORMAL (equivale ao botão n)
  zone <n> <ESTADO>      zona n -> ISOLADA|MONITORA|VIGIA|CONFIRMA|AL_NORMAL|AL_DEG
  central <ESTADO>       central -> DESARMADA|ARMADA|ATRASO|DISPARO
  arm                    central ARMADA, zonas VIGIA
  disarm                 central DESARMADA, zonas MONITORA
  degraded on|off        sinal MODO_DEGRADADO
  fault <1-4> on|off     falha da zona (evento fault, FT-004)
  isolate <1-4> [off]    zona ISOLADA (ou de volta ao repouso)
  scenario simultaneous  zonas 1 e 2 em AL_NORMAL no mesmo retrato
  scenario degraded <z>  zona em AL_DEG (alarme degradado)
  recover                sem falhas nem isolamentos, zonas em repouso
  replay                 republica o último evento com o MESMO seq (teste de duplicidade)
  reply accept|refuse|silent   como a central simulada responde a comandos (padrão: accept)
  offline                derruba a conexão sem DISCONNECT (o broker publica o LWT) e encerra
  wait <segundos>        pausa
  status                 mostra o retrato atual
  help / quit
"""

from __future__ import annotations

import argparse
import copy
import json
import shlex
import ssl
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import paho.mqtt.client as mqtt

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / "infra" / "local" / ".env"
CA_FILE = ROOT / "infra" / "local" / "generated" / "ca.crt"
BOOT_ID_FILE = ROOT / "infra" / "local" / "generated" / "sim_boot_id"  # fora do Git

DEVICE_ID = "central-sim"
TOPIC_ROOT = f"perimeter/v1/{DEVICE_ID}"
DIAG_PERIOD_S = 30
CENTRAL_RESPONSE_TIMEOUT_S = 3  # mesmo prazo do gateway (FT-002)
FW_VERSION = "sim-0.1.0"

ZONE_STATES = ("ISOLADA", "MONITORA", "VIGIA", "CONFIRMA", "AL_NORMAL", "AL_DEG")
CENTRAL_STATES = ("DESARMADA", "ARMADA", "ATRASO", "DISPARO")


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def read_env() -> dict[str, str]:
    pairs = (line.split("=", 1) for line in ENV_FILE.read_text().splitlines() if "=" in line)
    return {k.strip(): v.strip() for k, v in pairs if not k.startswith("#")}


def zone_snapshot(zone: int, state: str) -> dict:
    """Flags coerentes com o estado, só para o retrato ficar legível (não é regra de MEF)."""
    return {"zone": zone, "state": state,
            "al": state in ("CONFIRMA", "AL_NORMAL", "AL_DEG"),
            "deg": state in ("AL_DEG", "ISOLADA"), "fault": False}


def next_boot_id() -> int:
    """Como a NVS do firmware: cresce a cada execução, mesmo se duas começarem no mesmo segundo.

    Um boot_id repetido faria o backend descartar eventos novos como duplicados (device:boot:seq).
    """
    last = int(BOOT_ID_FILE.read_text()) if BOOT_ID_FILE.exists() else 0
    boot_id = max(last + 1, int(time.time())) & 0xFFFFFFFF
    BOOT_ID_FILE.write_text(str(boot_id))
    return boot_id


def boot_report() -> dict:
    return {"central_state": "ARMADA", "degraded": False,
            "zones": [zone_snapshot(z, "VIGIA") for z in range(1, 5)]}


class SimulatedGateway:
    def __init__(self, host: str, port: int, password: str) -> None:
        self.boot_id = next_boot_id()
        self.seq = 0
        self.started = time.monotonic()
        self.report = boot_report()
        self.last_event: dict | None = None
        # Comandos (FT-002): mesmo comportamento do gateway, com resposta simulada (D-017).
        self.reply_mode: Literal["accept", "refuse", "silent"] = "accept"
        self.seen_cmd_ids: set[str] = set()
        # Mensagens de comando chegam em outra thread: um lock serializa seq e retrato.
        self.lock = threading.RLock()
        self.connected = threading.Event()
        self.diag_thread: threading.Thread | None = None

        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=DEVICE_ID,
                                  clean_session=True)
        self.client.username_pw_set(DEVICE_ID, password)
        self.client.tls_set(ca_certs=str(CA_FILE), tls_version=ssl.PROTOCOL_TLS_CLIENT)
        self.client.will_set(f"{TOPIC_ROOT}/status", json.dumps(
            {"schema": "perimeter.status/1", "device_id": DEVICE_ID, "online": False,
             "boot_id": self.boot_id}), qos=1, retain=True)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.connect(host, port, keepalive=15)
        self.client.loop_start()
        if not self.connected.wait(10):
            sys.exit("não conectou ao broker (veja infra/local e o .env)")

    # --- MQTT -------------------------------------------------------------------------------
    def _on_connect(self, client, _userdata, _flags, reason_code, _props) -> None:
        if reason_code.is_failure:
            print(f"conexão recusada: {reason_code}")
            return
        self._publish("status", {"schema": "perimeter.status/1", "device_id": DEVICE_ID,
                                 "online": True, "boot_id": self.boot_id,
                                 "fw_version": FW_VERSION, "reset_reason": "SIMULATOR",
                                 "ts": now_iso()}, retain=True, wait=False)
        # Dentro do callback não se pode esperar PUBACK: o callback roda na thread de rede.
        self._publish_state(wait=False)
        client.subscribe(f"{TOPIC_ROOT}/cmd", qos=1)
        self.connected.set()
        # Reconexões chamam este callback de novo: uma única tarefa de diagnóstico por execução.
        if self.diag_thread is None:
            self.diag_thread = threading.Thread(target=self._diag_loop, daemon=True)
            self.diag_thread.start()

    def _publish(self, suffix: str, payload: dict, retain: bool = False, qos: int = 1,
                 wait: bool = True) -> None:
        info = self.client.publish(f"{TOPIC_ROOT}/{suffix}", json.dumps(payload), qos=qos,
                                   retain=retain)
        if qos and wait:
            info.wait_for_publish(5)  # espera o PUBACK, como a outbox do firmware

    def _envelope(self) -> dict:
        with self.lock:
            self.seq += 1
        return {"device_id": DEVICE_ID, "boot_id": self.boot_id, "seq": self.seq,
                "ts": now_iso(), "uptime_ms": int((time.monotonic() - self.started) * 1000),
                "origin": "debug", "test": True}

    def _publish_state(self, wait: bool = True) -> None:
        self._publish("state", {"schema": "perimeter.state/1", **self._envelope(),
                                **copy.deepcopy(self.report)}, retain=True, wait=wait)

    def _diag_loop(self) -> None:
        while True:
            time.sleep(DIAG_PERIOD_S)
            if not self.connected.is_set():
                continue
            self._publish("diag", {
                "schema": "perimeter.diag/1", "device_id": DEVICE_ID, "boot_id": self.boot_id,
                "uptime_ms": int((time.monotonic() - self.started) * 1000), "ts": now_iso(),
                "free_heap": 200000, "min_free_heap": 190000, "wifi_rssi": -50,
                "outbox_depth": 0, "outbox_dropped": 0, "mqtt_reconnects": 0}, qos=0)

    # --- Retratos ---------------------------------------------------------------------------
    def apply(self, new_report: dict, reason: str) -> None:
        """Publica um evento por campo alterado e depois o retrato (mesma regra do gateway)."""
        with self.lock:
            self._apply(new_report, reason)

    def _apply(self, new_report: dict, reason: str) -> None:
        old = self.report
        self.report = new_report
        common = {"central_state": new_report["central_state"],
                  "degraded": new_report["degraded"], "reason": reason}
        if old["central_state"] != new_report["central_state"]:
            self._event({"type": "central_state_changed", **common})
        for before, after in zip(old["zones"], new_report["zones"], strict=True):
            if before["state"] != after["state"]:
                self._event({"type": "zone_state_changed", "zone": after["zone"],
                             "zone_state": after["state"], **common})
            if before["fault"] != after["fault"]:  # FT-004: mesma regra do report_diff
                self._event({"type": "fault", "zone": after["zone"], "fault_code": "zone_fault",
                             "fault_active": after["fault"], **common})
        self._publish_state()

    def _event(self, fields: dict) -> None:
        self.last_event = {"schema": "perimeter.event/1", **self._envelope(), **fields}
        self._publish("event", self.last_event)
        state = fields.get("zone_state", fields["central_state"])
        print(f"  event seq={self.last_event['seq']} {fields['type']} "
              f"zona={fields.get('zone', '-')} estado={state}")

    def set_zone(self, zone: int, state: str, reason: str) -> None:
        if not 1 <= zone <= len(self.report["zones"]):
            raise ValueError(f"zona {zone} fora de 1..4")  # zona 0 alteraria a zona 4 (índice -1)
        report = copy.deepcopy(self.report)
        report["zones"][zone - 1] = zone_snapshot(zone, state)
        self.apply(report, reason)

    def scenario(self, change, reason: str = "debug_scenario") -> None:
        """Cenários da FT-004 (D-026): muda as zonas e recalcula o MODO_DEGRADADO simulado."""
        with self.lock:
            report = copy.deepcopy(self.report)
            change(report["zones"])
            report["degraded"] = any(z["deg"] or z["fault"] or z["state"] == "ISOLADA"
                                     for z in report["zones"])
            self._apply(report, reason)

    def resting_state(self) -> str:
        return "MONITORA" if self.report["central_state"] == "DESARMADA" else "VIGIA"

    def replay(self) -> None:
        if self.last_event is None:
            print("  nenhum evento para repetir")
            return
        self._publish("event", self.last_event)
        print(f"  event seq={self.last_event['seq']} REPETIDO")

    # --- Comandos (FT-002) ------------------------------------------------------------------
    def _on_message(self, _client, _userdata, message) -> None:
        # O callback roda na thread de rede, onde não se pode esperar PUBACK: trata em outra thread.
        threading.Thread(target=self._handle_command, args=(message.payload,), daemon=True).start()

    def _cmd_result(self, cmd_id: str, stage: str, outcome: str, reason: str | None = None,
                    central_state: str | None = None) -> None:
        payload = {"schema": "perimeter.cmd_result/1", **self._envelope(), "cmd_id": cmd_id,
                   "stage": stage, "outcome": outcome}
        if reason:
            payload["reason"] = reason
        if central_state:
            payload["central_state"] = central_state
        self._publish("cmd_result", payload)
        print(f"  cmd_result {cmd_id[:8]} {stage}/{outcome}" + (f" ({reason})" if reason else ""))

    def _handle_command(self, raw: bytes) -> None:
        """Mesmas validações do gateway; a resposta da central é a escolhida em `reply`."""
        try:
            cmd = json.loads(raw)
            cmd_id, cmd_type = str(cmd["cmd_id"]), cmd["type"]
            expires_at = datetime.fromisoformat(cmd["expires_at"].replace("Z", "+00:00"))
            if cmd_type not in ("ARM", "DISARM"):
                raise ValueError(cmd_type)
        except (ValueError, KeyError, TypeError, AttributeError):
            cmd_id = cmd.get("cmd_id") if isinstance(cmd, dict) else None
            if cmd_id:
                self._cmd_result(str(cmd_id), "RECEIVED", "INVALID", "bad_payload")
            return
        print(f"> comando {cmd_type} {cmd_id[:8]} (reply={self.reply_mode})")
        with self.lock:
            if cmd_id in self.seen_cmd_ids:
                self._cmd_result(cmd_id, "RECEIVED", "DUPLICATE", "duplicate")
                return
            self.seen_cmd_ids.add(cmd_id)
        if expires_at <= datetime.now(UTC):
            self._cmd_result(cmd_id, "RECEIVED", "EXPIRED", "expired")
            return
        self._cmd_result(cmd_id, "RECEIVED", "FORWARDED")

        if self.reply_mode == "silent":
            time.sleep(CENTRAL_RESPONSE_TIMEOUT_S)  # o gateway desiste de esperar a central
            self._cmd_result(cmd_id, "COMPLETED", "NO_RESPONSE", "central_silent")
        elif self.reply_mode == "refuse":
            self._cmd_result(cmd_id, "COMPLETED", "REFUSED", "debug_refused",
                             self.report["central_state"])
        else:
            central, zones = (("ARMADA", "VIGIA") if cmd_type == "ARM"
                              else ("DESARMADA", "MONITORA"))
            self.apply({"central_state": central, "degraded": self.report["degraded"],
                        "zones": [zone_snapshot(z, zones) for z in range(1, 5)]}, "debug_command")
            self._cmd_result(cmd_id, "COMPLETED", "CONFIRMED", central_state=central)

    def drop_connection(self) -> None:
        """Fecha o socket sem DISCONNECT: o broker trata como queda e publica o LWT."""
        self.connected.clear()
        self.client.loop_stop()
        sock = self.client.socket()
        if sock is not None:
            sock.close()


def zone_index(text: str) -> int:
    zone = int(text)
    if not 1 <= zone <= 4:
        raise ValueError(f"zona {zone} fora de 1..4")
    return zone - 1


def set_keeping_fault(zones: list[dict], index: int, state: str) -> None:
    """Troca o estado da zona mantendo a falha, que é independente do estado (sinal F_Z)."""
    fault = zones[index]["fault"]
    zones[index] = zone_snapshot(index + 1, state) | {"fault": fault}


def execute(gw: SimulatedGateway, line: str) -> bool:
    """Executa um comando; devolve False para encerrar."""
    args = shlex.split(line)
    if not args:
        return True
    cmd, rest = args[0].lower(), args[1:]
    try:
        match cmd:
            case "press":
                gw.set_zone(int(rest[0]), "AL_NORMAL", "debug_button")
            case "zone" if rest[1].upper() in ZONE_STATES:
                gw.set_zone(int(rest[0]), rest[1].upper(), "debug_console")
            case "central" if rest[0].upper() in CENTRAL_STATES:
                gw.apply({**copy.deepcopy(gw.report), "central_state": rest[0].upper()},
                         "debug_console")
            case "arm":
                gw.apply({"central_state": "ARMADA", "degraded": gw.report["degraded"],
                          "zones": [zone_snapshot(z, "VIGIA") for z in range(1, 5)]},
                         "debug_console")
            case "disarm":
                gw.apply({"central_state": "DESARMADA", "degraded": gw.report["degraded"],
                          "zones": [zone_snapshot(z, "MONITORA") for z in range(1, 5)]},
                         "debug_console")
            case "degraded" if rest[0] in ("on", "off"):
                gw.apply({**copy.deepcopy(gw.report), "degraded": rest[0] == "on"},
                         "debug_console")
            case "fault" if rest[1] in ("on", "off"):
                zone = zone_index(rest[0])
                gw.scenario(lambda zones: zones[zone].update(fault=rest[1] == "on"))
            case "isolate" if len(rest) == 1 or rest[1] == "off":
                zone, isolated = zone_index(rest[0]), len(rest) == 1
                state = "ISOLADA" if isolated else gw.resting_state()
                gw.scenario(lambda zones: set_keeping_fault(zones, zone, state))
            case "scenario" if rest[0] == "simultaneous":
                gw.scenario(lambda zones: [set_keeping_fault(zones, i, "AL_NORMAL")
                                           for i in (0, 1)])
            case "scenario" if rest[0] == "degraded":
                zone = zone_index(rest[1])
                gw.scenario(lambda zones: set_keeping_fault(zones, zone, "AL_DEG"))
            case "recover":
                state = gw.resting_state()
                gw.scenario(lambda zones: zones.__setitem__(
                    slice(None), [zone_snapshot(z, state) for z in range(1, 5)]))
            case "reply" if rest and rest[0] in ("accept", "refuse", "silent"):
                gw.reply_mode = rest[0]
                print(f"  central responderá: {rest[0]}")
            case "replay":
                gw.replay()
            case "offline":
                gw.drop_connection()
                print("  conexão derrubada; o broker deve publicar o LWT")
                return False
            case "wait":
                time.sleep(float(rest[0]))
            case "status":
                print(json.dumps(gw.report, indent=2))
            case "help":
                print(__doc__)
            case "quit" | "exit":
                return False
            case _:
                print(f"  comando inválido: {line!r} (digite help)")
    except (IndexError, ValueError):
        print(f"  argumentos inválidos: {line!r} (digite help)")
    return True


def main() -> int:
    global ENV_FILE, CA_FILE
    parser = argparse.ArgumentParser(description="Simulador de gateway (contrato MQTT v1)")
    parser.add_argument("--host", help="padrão: localhost (ou o nome público com --nuvem)")
    parser.add_argument("--port", type=int, default=8883)
    parser.add_argument("--nuvem", action="store_true",
                        help="usa senhas e CA da GCP (infra/gcp/.env e infra/gcp/generated)")
    parser.add_argument("--run", help='comandos separados por ";" (modo não interativo)')
    args = parser.parse_args()

    if args.nuvem:
        ENV_FILE = ROOT / "infra" / "gcp" / ".env"
        CA_FILE = ROOT / "infra" / "gcp" / "generated" / "ca.crt"
    env = read_env()
    host = args.host or (env["PUBLIC_HOST"] if args.nuvem else "localhost")
    gw = SimulatedGateway(host, args.port, env["MQTT_DEVICE_PASSWORD_CENTRAL_SIM"])
    print(f"conectado como {DEVICE_ID} (boot_id={gw.boot_id})")

    if args.run:
        for line in args.run.split(";"):
            print(f"> {line.strip()}")
            if not execute(gw, line):
                return 0
        time.sleep(0.5)
    else:
        while True:
            try:
                line = input("sim> ")
            except EOFError:
                break
            if not execute(gw, line):
                return 0
    # Saída limpa não dispara o LWT; publica o offline explicitamente.
    gw.connected.clear()
    gw._publish("status", {"schema": "perimeter.status/1", "device_id": DEVICE_ID,
                           "online": False, "boot_id": gw.boot_id}, retain=True)
    gw.client.disconnect()
    gw.client.loop_stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
