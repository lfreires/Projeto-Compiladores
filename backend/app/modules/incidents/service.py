from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts.mqtt_v1 import EventMessage, ZoneState
from app.modules.incidents.models import Incident
from app.modules.incidents.rules import Action, EventFacts, decide


async def apply_event(
    session: AsyncSession, msg: EventMessage, received_at: datetime
) -> tuple[Action, Incident | None]:
    """Aplica as regras ao evento e devolve a ação tomada e o incidente afetado."""
    incident = await session.scalar(
        select(Incident)
        .where(Incident.device_id == msg.device_id, Incident.status == "OPEN")
        .with_for_update()
    )
    facts = EventFacts(msg.type, msg.zone, msg.zone_state, msg.central_state)
    action = decide(frozenset(incident.zones) if incident else None, facts)

    match action:
        case Action.OPEN:
            incident = Incident(
                device_id=msg.device_id, status="OPEN", zones=[msg.zone],
                confirmed=msg.zone_state is ZoneState.AL_NORMAL,
                degraded=msg.zone_state is ZoneState.AL_DEG or msg.degraded,
                test=msg.test, opened_at=received_at, last_event_at=received_at,
            )
            session.add(incident)
        case Action.ADD_ZONE | Action.UPDATE:
            if action is Action.ADD_ZONE:
                incident.zones = [*incident.zones, msg.zone]
            incident.confirmed |= msg.zone_state is ZoneState.AL_NORMAL
            incident.degraded |= msg.zone_state is ZoneState.AL_DEG or msg.degraded
            incident.test |= msg.test
            incident.last_event_at = received_at
        case Action.CLOSE:
            incident.status = "CLOSED"
            incident.closed_at = received_at
            incident.last_event_at = received_at
        case Action.NONE:
            pass

    await session.flush()
    return action, incident
