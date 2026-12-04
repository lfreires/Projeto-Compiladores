"""Montagem e envio do e-mail de alerta."""

from dataclasses import dataclass
from datetime import datetime
from email.message import EmailMessage
from zoneinfo import ZoneInfo

import aiosmtplib

from app.core.config import Settings

_ZONE_LABELS = {
    1: "Z1 — presença (PIR) + óptico",
    2: "Z2 — magnético (reed) + ultrassônico",
    3: "Z3 — vibração + força",
    4: "Z4 — som + capacitivo",
}


@dataclass(frozen=True, slots=True)
class AlertContent:
    device_id: str
    incident_id: int
    kind: str              # opened | zone_added
    trigger_zone: int
    incident_zones: list[int]
    zone_state: str
    central_state: str
    degraded: bool
    reason: str | None
    test: bool
    occurred_at: datetime  # horário do dispositivo, ou do recebimento se o relógio não sincronizou


def build_alert(content: AlertContent, tz_name: str) -> tuple[str, str]:
    """Devolve (assunto, corpo). Toda informação exigida pelo PDF aparece no corpo."""
    tag = "[TESTE] " if content.test else ""
    headline = "Novo disparo" if content.kind == "opened" else "Nova zona violada"
    subject = (f"{tag}ALARME {content.device_id} — {headline}: "
               f"Zona {content.trigger_zone}")
    when = content.occurred_at.astimezone(ZoneInfo(tz_name)).strftime("%d/%m/%Y %H:%M:%S")
    zones = "\n".join(f"  • {_ZONE_LABELS.get(z, f'Zona {z}')}" for z in content.incident_zones)
    body = f"""{tag}{headline} na central {content.device_id}

Zona que disparou: {_ZONE_LABELS.get(content.trigger_zone)}
Zonas violadas neste incidente (#{content.incident_id}):
{zones}

Data e horário:    {when} ({tz_name})
Tipo de evento:    mudança de estado da zona -> {content.zone_state}
Estado da central: {content.central_state}
Modo degradado:    {"SIM" if content.degraded else "não"}
Motivo:            {content.reason or "—"}
Evento de teste:   {"SIM — gerado em ensaio, não é uma intrusão real" if content.test else "não"}

Mensagem automática do sistema perimétrico. O alarme local segue operando na central.
"""
    return subject, body


async def send_email(settings: Settings, recipients: list[str], subject: str, body: str) -> None:
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = ", ".join(recipients)
    message["Subject"] = subject
    message.set_content(body)
    await aiosmtplib.send(message, hostname=settings.smtp_host, port=settings.smtp_port,
                          timeout=10)
