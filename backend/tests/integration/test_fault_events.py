"""Evento `fault` (FT-004): guardado no histórico e devolvido com `fault_active`."""

from app.contracts.mqtt_v1 import EventMessage
from app.modules.events.router import EventOut
from app.modules.ingest import handlers
from app.modules.stats.service import consultar_eventos
from tests.integration.conftest import requires_database
from tests.integration.test_ingest_handlers import DEVICE, envelope

pytestmark = requires_database


def fault_event(seq: int, zone: int, active: bool) -> EventMessage:
    return EventMessage.model_validate({
        "schema": "perimeter.event/1", **envelope(seq), "type": "fault", "zone": zone,
        "fault_code": "zone_fault", "fault_active": active, "central_state": "ARMADA",
        "degraded": active})


async def test_fault_events_keep_whether_the_fault_started_or_ended(session_factory) -> None:
    for seq, active in ((1, True), (2, False)):
        async with session_factory() as session:
            await handlers.handle_event(session, fault_event(seq, 2, active))
    async with session_factory() as session:
        rows = await consultar_eventos(session, device_id=DEVICE, type_="fault")
        out = [EventOut.model_validate(r, from_attributes=True) for r in rows]
    assert [(e.zone, e.fault_code, e.fault_active, e.incident_id) for e in out] == [
        (2, "zone_fault", False, None), (2, "zone_fault", True, None)]
