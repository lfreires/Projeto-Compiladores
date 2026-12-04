import logging

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.core.config import get_settings
from app.core.db import SessionFactory, utcnow
from app.modules.notifications.email import AlertContent, build_alert, send_email
from app.modules.notifications.models import Notification

log = logging.getLogger(__name__)


async def dispatch_alert(content: AlertContent) -> None:
    """Registra e envia o alerta uma única vez por (incidente, tipo, zona, canal).

    Roda fora da transação de ingestão: uma falha de SMTP não pode atrasar nem desfazer
    o registro do evento. A falha fica registrada para diagnóstico.
    """
    settings = get_settings()
    recipients = settings.alert_recipients
    if not recipients:
        log.warning("ALERT_EMAIL_TO vazio: alerta do incidente %s não enviado", content.incident_id)
        return

    async with SessionFactory() as session:
        notification_id = await session.scalar(
            insert(Notification)
            .values(incident_id=content.incident_id, kind=content.kind, zone=content.trigger_zone,
                    channel="email", recipients=",".join(recipients), status="pending",
                    created_at=utcnow())
            .on_conflict_do_nothing(constraint="uq_notification_once")
            .returning(Notification.id)
        )
        await session.commit()
        if notification_id is None:
            return  # já notificado

        subject, body = build_alert(content, settings.display_timezone)
        notification = await session.scalar(
            select(Notification).where(Notification.id == notification_id))
        try:
            await send_email(settings, recipients, subject, body)
            notification.status, notification.sent_at = "sent", utcnow()
            log.info("alerta enviado: %s", subject)
        except Exception as exc:  # qualquer falha de envio é registrada, nunca propagada
            notification.status, notification.error = "failed", repr(exc)[:500]
            log.error("falha ao enviar alerta do incidente %s: %r", content.incident_id, exc)
        await session.commit()
