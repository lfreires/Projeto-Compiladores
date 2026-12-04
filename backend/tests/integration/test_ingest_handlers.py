"""Handlers de ingestão contra um PostgreSQL real (FT-001: CA-2, CA-5, CA-6, CA-7).

Executa somente com TEST_DATABASE_URL definido, por exemplo:
  $env:TEST_DATABASE_URL = "postgresql+asyncpg://perimeter:<senha>@localhost:5432/perimeter_test"
O banco de teste é criado se não existir e as tabelas são recriadas a cada teste.
"""

import os
from collections.abc import AsyncIterator
from urllib.parse import urlsplit

import asyncpg
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.contracts.mqtt_v1 import EventMessage, StateMessage, StatusMessage
from app.core.db import Base
from app.modules.devices.models import Device
from app.modules.events.models import Event
from app.modules.incidents.models import Incident
from app.modules.ingest import handlers
from app.modules.notifications import models as _notifications  # noqa: F401  (registra tabela)

TEST_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not TEST_URL, reason="TEST_DATABASE_URL não definido")

DEVICE = "central-it"


async def _ensure_database(url: str) -> None:
    parts = urlsplit(url.replace("+asyncpg", ""))
    name = parts.path.lstrip("/")
    admin = await asyncpg.connect(user=parts.username, password=parts.password,
                                  host=parts.hostname, port=parts.port or 5432,
                                  database="postgres")
    try:
        exists = await admin.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", name)
        if not exists:
            await admin.execute(f'CREATE DATABASE "{name}"')
    finally:
        await admin.close()


@pytest.fixture
async def session_factory() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    await _ensure_database(TEST_URL)
    engine = create_async_engine(TEST_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


@pytest.fixture
def alerts(monkeypatch: pytest.MonkeyPatch) -> list:
    """Captura os alertas em vez de enviar e-mail."""
    sent: list = []

    async def fake_dispatch(content) -> None:
        sent.append(content)

    monkeypatch.setattr(handlers, "dispatch_alert", fake_dispatch)
    return sent


def envelope(seq: int, boot_id: int = 1) -> dict:
    return {"device_id": DEVICE, "boot_id": boot_id, "seq": seq, "ts": None,
            "uptime_ms": seq * 10, "origin": "debug", "test": True}


def zone_event(seq: int, zone: int, state: str, central: str = "ARMADA") -> EventMessage:
    return EventMessage.model_validate({
        "schema": "perimeter.event/1", **envelope(seq), "type": "zone_state_changed",
        "zone": zone, "zone_state": state, "central_state": central, "degraded": False})


def central_event(seq: int, central: str) -> EventMessage:
    return EventMessage.model_validate({
        "schema": "perimeter.event/1", **envelope(seq), "type": "central_state_changed",
        "central_state": central, "degraded": False})


def state_msg(seq: int, zone1: str, boot_id: int = 1) -> StateMessage:
    zones = [{"zone": z, "state": zone1 if z == 1 else "VIGIA", "al": False, "deg": False,
              "fault": False} for z in range(1, 5)]
    return StateMessage.model_validate({"schema": "perimeter.state/1", **envelope(seq, boot_id),
                                        "central_state": "ARMADA", "degraded": False,
                                        "zones": zones})


def status_msg(online: bool, boot_id: int) -> StatusMessage:
    return StatusMessage.model_validate({"schema": "perimeter.status/1", "device_id": DEVICE,
                                         "online": online, "boot_id": boot_id})


async def run(factory, handler, msg) -> None:
    async with factory() as session:
        await handler(session, msg)


async def scalar(factory, query):
    async with factory() as session:
        return await session.scalar(query)


async def test_duplicate_event_is_stored_once(session_factory, alerts) -> None:  # CA-2
    event = zone_event(5, 1, "AL_NORMAL")
    await run(session_factory, handlers.handle_event, event)
    await run(session_factory, handlers.handle_event, event)

    assert await scalar(session_factory, select(func.count()).select_from(Event)) == 1
    assert await scalar(session_factory, select(func.count()).select_from(Incident)) == 1
    assert len(alerts) == 1


async def test_second_zone_joins_incident_and_alerts_again(session_factory, alerts) -> None:  # CA-5
    await run(session_factory, handlers.handle_event, zone_event(1, 1, "AL_NORMAL"))
    await run(session_factory, handlers.handle_event, zone_event(2, 2, "AL_NORMAL"))

    incident = await scalar(session_factory, select(Incident))
    assert incident.zones == [1, 2]
    assert [a.kind for a in alerts] == ["opened", "zone_added"]
    assert [a.incident_zones for a in alerts] == [[1], [1, 2]]


async def test_confirmation_updates_same_incident_without_alert(
    session_factory, alerts
) -> None:  # CA-6
    await run(session_factory, handlers.handle_event, zone_event(1, 3, "CONFIRMA"))
    await run(session_factory, handlers.handle_event, zone_event(2, 3, "AL_NORMAL"))

    assert await scalar(session_factory, select(func.count()).select_from(Incident)) == 1
    incident = await scalar(session_factory, select(Incident))
    assert incident.confirmed is True
    assert len(alerts) == 1


async def test_disarm_closes_incident_and_links_events(session_factory, alerts) -> None:
    await run(session_factory, handlers.handle_event, zone_event(1, 1, "AL_DEG"))
    await run(session_factory, handlers.handle_event, central_event(2, "DESARMADA"))

    incident = await scalar(session_factory, select(Incident))
    assert incident.status == "CLOSED" and incident.degraded is True
    linked = await scalar(session_factory, select(func.count()).select_from(Event)
                          .where(Event.incident_id == incident.id))
    assert linked == 2


async def test_older_state_never_overwrites_newer(session_factory, alerts) -> None:
    await run(session_factory, handlers.handle_state, state_msg(10, "AL_NORMAL"))
    await run(session_factory, handlers.handle_state, state_msg(4, "VIGIA"))  # atrasado

    device = await scalar(session_factory, select(Device))
    assert device.state_seq == 10
    assert device.zones[0].state == "AL_NORMAL"

    await run(session_factory, handlers.handle_state, state_msg(1, "VIGIA", boot_id=2))  # novo boot
    device = await scalar(session_factory, select(Device))
    assert (device.state_boot_id, device.zones[0].state) == (2, "VIGIA")


async def test_late_lwt_from_previous_boot_is_ignored(session_factory, alerts) -> None:  # CA-7
    await run(session_factory, handlers.handle_status, status_msg(True, boot_id=7))
    await run(session_factory, handlers.handle_status, status_msg(False, boot_id=6))
    assert (await scalar(session_factory, select(Device))).online is True

    await run(session_factory, handlers.handle_status, status_msg(False, boot_id=7))
    assert (await scalar(session_factory, select(Device))).online is False
    async with session_factory() as session:
        types = (await session.scalars(select(Event.type).order_by(Event.id))).all()
    assert types == ["device_online", "device_offline"]
