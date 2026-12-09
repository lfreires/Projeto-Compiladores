# /// script
# requires-python = ">=3.11"
# dependencies = ["cryptography>=43"]
# ///
"""Gera os segredos do ambiente local de desenvolvimento.

Uso:  uv run tools/dev_setup.py [--host-ip 192.168.0.41] [--force-certs]

Gera (todos fora do Git):
  infra/local/.env                         senhas aleatórias do Postgres e do MQTT
  infra/local/generated/ca.{crt,key}       CA de desenvolvimento
  infra/local/generated/server.{crt,key}   certificado do broker (localhost, mosquitto, IP da LAN)
  infra/local/generated/passwd             senhas do Mosquitto (hash gerado pelo mosquitto_passwd)
  firmware/esp32/include/secrets.h         credenciais da ESP32 (Wi-Fi a preencher)

É idempotente: senhas existentes são preservadas; certificados só são refeitos com --force-certs
ou quando o IP da LAN muda.
"""

from __future__ import annotations

import argparse
import datetime as dt
import ipaddress
import os
import secrets
import socket
import subprocess
import sys
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ROOT / "infra" / "local"
GEN = LOCAL / "generated"
ENV_FILE = LOCAL / ".env"
SECRETS_H = ROOT / "firmware" / "esp32" / "include" / "secrets.h"

DEVICES = ("central-01", "central-sim")
MOSQUITTO_IMAGE = "eclipse-mosquitto:2.0.20"


def detect_lan_ip() -> str:
    """IP da interface usada para sair para a internet (não envia pacotes)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]


def read_env() -> dict[str, str]:
    if not ENV_FILE.exists():
        return {}
    pairs = (line.split("=", 1) for line in ENV_FILE.read_text().splitlines() if "=" in line)
    return {k.strip(): v.strip() for k, v in pairs if not k.startswith("#")}


def ensure_env(host_ip: str) -> dict[str, str]:
    env = read_env()
    defaults = {
        "POSTGRES_PASSWORD": secrets.token_urlsafe(18),
        "MQTT_BACKEND_PASSWORD": secrets.token_urlsafe(18),
        **{f"MQTT_DEVICE_PASSWORD_{d.upper().replace('-', '_')}": secrets.token_urlsafe(18)
           for d in DEVICES},
    }
    for key, value in defaults.items():
        env.setdefault(key, value)
    env["MQTT_PUBLIC_HOST"] = host_ip
    env.setdefault("ALERT_EMAIL_TO", "morador@exemplo.local")
    ENV_FILE.write_text(
        "# Gerado por tools/dev_setup.py — NÃO versionar\n"
        + "".join(f"{k}={v}\n" for k, v in env.items())
    )
    return env


def _write_key(path: Path, key: ec.EllipticCurvePrivateKey) -> None:
    path.write_bytes(key.private_bytes(serialization.Encoding.PEM,
                                       serialization.PrivateFormat.PKCS8,
                                       serialization.NoEncryption()))


def ensure_certs(host_ip: str, force: bool, gen: Path = GEN, extra_dns: tuple[str, ...] = (),
                 ca_common_name: str = "Perimeter Dev CA") -> None:
    """CA + certificado do broker em `gen`. `extra_dns` entra no SAN (ex.: nome público)."""
    gen.mkdir(parents=True, exist_ok=True)
    marker = gen / "server.ip"
    marker_text = " ".join((host_ip, *extra_dns))
    if not force and (gen / "server.crt").exists() and marker.exists() \
            and marker.read_text() == marker_text:
        print(f"  certificados ok ({marker_text})")
        return

    now = dt.datetime.now(dt.UTC)
    if force or not (gen / "ca.crt").exists():
        ca_key = ec.generate_private_key(ec.SECP256R1())
        ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, ca_common_name)])
        ca_cert = (
            x509.CertificateBuilder()
            .subject_name(ca_name).issuer_name(ca_name)
            .public_key(ca_key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - dt.timedelta(days=1))
            .not_valid_after(now + dt.timedelta(days=3650))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .add_extension(x509.KeyUsage(digital_signature=True, key_cert_sign=True, crl_sign=True,
                                         content_commitment=False, key_encipherment=False,
                                         data_encipherment=False, key_agreement=False,
                                         encipher_only=False, decipher_only=False), critical=True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()),
                           critical=False)
            .sign(ca_key, hashes.SHA256())
        )
        _write_key(gen / "ca.key", ca_key)
        (gen / "ca.crt").write_bytes(ca_cert.public_bytes(serialization.Encoding.PEM))
    ca_key = serialization.load_pem_private_key((gen / "ca.key").read_bytes(), None)
    ca_cert = x509.load_pem_x509_certificate((gen / "ca.crt").read_bytes())

    # O mbedTLS 2.x do core Arduino compara o host como texto contra os nomes DNS do certificado,
    # por isso o IP também entra como DNSName, além de IPAddress.
    sans: list[x509.GeneralName] = [
        x509.DNSName("localhost"), x509.DNSName("mosquitto"), x509.DNSName(host_ip),
        x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
        x509.IPAddress(ipaddress.ip_address(host_ip)),
        *(x509.DNSName(name) for name in extra_dns),
    ]
    server_key = ec.generate_private_key(ec.SECP256R1())
    server_cert = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, host_ip)]))
        .issuer_name(ca_cert.subject)
        .public_key(server_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(days=1))
        .not_valid_after(now + dt.timedelta(days=825))
        .add_extension(x509.SubjectAlternativeName(sans), critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]),
                       critical=False)
        # SKI/AKI: o Python 3.13 (verificação X.509 estrita) recusa certificados sem eles (KI-01).
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(server_key.public_key()),
                       critical=False)
        .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
                       critical=False)
        .sign(ca_key, hashes.SHA256())
    )
    _write_key(gen / "server.key", server_key)
    (gen / "server.crt").write_bytes(server_cert.public_bytes(serialization.Encoding.PEM))
    marker.write_text(marker_text)
    print(f"  certificados gerados (SAN: localhost, mosquitto, 127.0.0.1, {marker_text})")


def ensure_passwd(env: dict[str, str], gen: Path = GEN) -> None:
    users = {"backend": env["MQTT_BACKEND_PASSWORD"]}
    users |= {d: env[f"MQTT_DEVICE_PASSWORD_{d.upper().replace('-', '_')}"] for d in DEVICES}
    plain = gen / "passwd"
    plain.write_text("".join(f"{u}:{p}\n" for u, p in users.items()))
    # Converte o arquivo para hashes PBKDF2 usando a própria ferramenta do Mosquitto.
    subprocess.run(
        ["docker", "run", "--rm", "-v", f"{gen}:/work", MOSQUITTO_IMAGE,
         "mosquitto_passwd", "-U", "/work/passwd"],
        check=True, capture_output=True,
    )
    print(f"  passwd do Mosquitto gerado ({', '.join(users)})")


def ensure_firmware_secrets(env: dict[str, str], host_ip: str, gen: Path = GEN,
                            generator: str = "tools/dev_setup.py") -> None:
    ca_pem = (gen / "ca.crt").read_text().strip()
    existing = SECRETS_H.read_text() if SECRETS_H.exists() else ""
    ssid = os.environ.get("WIFI_SSID") or _extract(existing, "WIFI_SSID") or "SEU_WIFI"
    wifi_pass = (os.environ.get("WIFI_PASSWORD") or _extract(existing, "WIFI_PASSWORD")
                 or "SUA_SENHA")
    SECRETS_H.parent.mkdir(parents=True, exist_ok=True)
    SECRETS_H.write_text(f"""// Gerado por {generator} — NÃO versionar (está no .gitignore).
// Edite apenas WIFI_SSID e WIFI_PASSWORD; o restante é regenerado pelo script.
#pragma once

#define WIFI_SSID "{ssid}"
#define WIFI_PASSWORD "{wifi_pass}"

#define MQTT_HOST "{host_ip}"
#define MQTT_PORT 8883
#define DEVICE_ID "central-01"
#define MQTT_PASSWORD "{env['MQTT_DEVICE_PASSWORD_CENTRAL_01']}"

static const char MQTT_CA_CERT[] = R"PEM(
{ca_pem}
)PEM";
""")
    print(f"  {SECRETS_H.relative_to(ROOT)} gerado (Wi-Fi: {ssid})")


def _extract(text: str, name: str) -> str | None:
    for line in text.splitlines():
        if line.startswith(f"#define {name} "):
            value = line.split(" ", 2)[2].strip().strip('"')
            return None if value in ("SEU_WIFI", "SUA_SENHA") else value
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host-ip", help="IP do PC na rede Wi-Fi (padrão: detectado)")
    parser.add_argument("--force-certs", action="store_true")
    args = parser.parse_args()

    host_ip = args.host_ip or detect_lan_ip()
    print(f"IP do broker para a ESP32: {host_ip}")
    env = ensure_env(host_ip)
    ensure_certs(host_ip, args.force_certs)
    ensure_passwd(env)
    ensure_firmware_secrets(env, host_ip)
    print("Pronto. Suba o ambiente com: docker compose -f infra/local/docker-compose.yml up -d")
    return 0


if __name__ == "__main__":
    sys.exit(main())
