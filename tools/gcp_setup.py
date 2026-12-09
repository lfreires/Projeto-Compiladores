# /// script
# requires-python = ">=3.11"
# dependencies = ["cryptography>=43"]
# ///
"""Gera os segredos da central na GCP (FT-008, D-035).

Uso:  uv run tools/gcp_setup.py [--ip 34.1.2.3] [--firmware] [--force-certs]

Gera (todos fora do Git):
  infra/gcp/.env                           senhas do Postgres e do MQTT, nome público
  infra/gcp/generated/ca.{crt,key}         CA própria da nuvem (separada da local)
  infra/gcp/generated/server.{crt,key}     certificado do broker (IP e <ip>.sslip.io)
  infra/gcp/generated/passwd               senhas do Mosquitto (hash PBKDF2)

Com --firmware, também reescreve firmware/esp32/include/secrets.h apontando a ESP32 para a nuvem
(o Wi-Fi já preenchido é preservado). Para voltar ao broker local: uv run tools/dev_setup.py

O IP vem de --ip ou da saída do Terraform (infra/gcp/terraform). É idempotente: senhas existentes
são preservadas; certificados só são refeitos com --force-certs ou quando o IP muda.
"""

from __future__ import annotations

import argparse
import ipaddress
import secrets
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dev_setup  # noqa: E402  (reaproveita CA, certificados, passwd e secrets.h)

ROOT = dev_setup.ROOT
GCP = ROOT / "infra" / "gcp"
GEN = GCP / "generated"
ENV_FILE = GCP / ".env"
TERRAFORM = GCP / "terraform"


def public_host(ip: str) -> str:
    return f"{ip.replace('.', '-')}.sslip.io"


def terraform_ip() -> str:
    result = subprocess.run(
        ["terraform", f"-chdir={TERRAFORM}", "output", "-raw", "ip"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0 or not result.stdout.strip():
        sys.exit("IP não encontrado: rode o terraform apply antes ou passe --ip")
    return result.stdout.strip()


def ensure_env(ip: str) -> dict[str, str]:
    env: dict[str, str] = {}
    if ENV_FILE.exists():
        pairs = (line.split("=", 1) for line in ENV_FILE.read_text().splitlines() if "=" in line)
        env = {k.strip(): v.strip() for k, v in pairs if not k.startswith("#")}
    defaults = {
        "POSTGRES_PASSWORD": secrets.token_urlsafe(18),
        "MQTT_BACKEND_PASSWORD": secrets.token_urlsafe(18),
        **{
            f"MQTT_DEVICE_PASSWORD_{d.upper().replace('-', '_')}": secrets.token_urlsafe(18)
            for d in dev_setup.DEVICES
        },
    }
    for key, value in defaults.items():
        env.setdefault(key, value)
    env["PUBLIC_IP"] = ip
    env["PUBLIC_HOST"] = public_host(ip)
    env.setdefault("ALERT_EMAIL_TO", "morador@exemplo.local")
    GCP.mkdir(parents=True, exist_ok=True)
    ENV_FILE.write_text(
        "# Gerado por tools/gcp_setup.py — NÃO versionar\n"
        + "".join(f"{k}={v}\n" for k, v in env.items())
    )
    return env


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ip", help="IP externo da VM (padrão: saída do Terraform)")
    parser.add_argument(
        "--firmware",
        action="store_true",
        help="reescreve o secrets.h da ESP32 para usar o broker da nuvem",
    )
    parser.add_argument("--force-certs", action="store_true")
    args = parser.parse_args()

    ip = args.ip or terraform_ip()
    ipaddress.ip_address(ip)  # falha cedo se não for um IP
    host = public_host(ip)
    print(f"Central na nuvem: {host} ({ip})")
    env = ensure_env(ip)
    dev_setup.ensure_certs(
        ip, args.force_certs, gen=GEN, extra_dns=(host,), ca_common_name="Perimeter Cloud CA"
    )
    dev_setup.ensure_passwd(env, gen=GEN)
    if args.firmware:
        dev_setup.ensure_firmware_secrets(env, host, gen=GEN, generator="tools/gcp_setup.py")
    print("Pronto. Implante com: .\\tools\\gcp_deploy.ps1")
    return 0


if __name__ == "__main__":
    sys.exit(main())
