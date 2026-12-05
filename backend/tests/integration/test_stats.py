"""Histórico filtrável e estatísticas contra um PostgreSQL real (FT-005)."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.contracts.mqtt_v1 import StateMessage
from app.modules.devices.models import Device
from app.modules.events.models import Event
from app.modules.incidents.models import Incident
from app.modules.ingest import handlers
from app.modules.stats.models import ConditionChange
from app.modules.stats.service import calcular_estatisticas, consultar_eventos
from tests.integration import test_auth_api
from tests.integration.conftest import requires_database
from tests.integration.test_auth_api import ADMIN_PW, DEVICE, client, login

pytestmark = requires_database
env = test_auth_api.env  # app ligada ao banco de teste, com login

START = datetime(2026, 12, 1, 3, 0, tzinfo=UTC)  # 00:00 de 1/12 em São Paulo
END = START + timedelta(days=2)
NOW = END + timedelta(days=1)


def at(hours: float) -> datetime:
    return START + timedelta(hours=hours)


def incident(opened: datetime, zones: list[int], degraded: bool = False,
             test: bool = False) -> Incident:
    return Incident(device_id=DEVICE, status="CLOSED", zones=zones, confirmed=True,
                    degraded=degraded, test=test, opened_at=opened, last_event_at=opened,
                    closed_at=opened + timedelta(minutes=5))


def link_event(kind: str, when: datetime, uid: str) -> Event:
    return Event(event_uid=uid, device_id=DEVICE, type=kind, origin="backend", test=False,
                 reason="lwt" if kind == "device_offline" else "POWERON", received_at=when)


def state(seq: int, when_degraded: bool, fault_zone: int | None, test: bool) -> StateMessage:
    zones = [{"zone": z, "state": "VIGIA", "al": False, "deg": False, "fault": z == fault_zone}
             for z in range(1, 5)]
    return StateMessage.model_validate({
        "schema": "perimeter.state/1", "device_id": DEVICE, "boot_id": 1, "seq": seq,
        "ts": None, "uptime_ms": seq, "origin": "debug" if test else "fpga", "test": test,
        "central_state": "ARMADA", "degraded": when_degraded, "zones": zones})


async def record_reports(factory, monkeypatch, reports) -> None:
    """Retratos (minuto, condição ativa, teste): degradação da central e falha na zona 2."""
    for seq, (minute, active, test) in enumerate(reports, start=1):
        monkeypatch.setattr(handlers, "utcnow", lambda m=minute: START + timedelta(minutes=m))
        async with factory() as session:
            await handlers.handle_state(session, state(seq, active, 2 if active else None, test))


# Caso da revisão: real ativo → teste inativo → real inativo.
MIXED_REPORTS = [(0, False, False), (10, True, False), (20, False, True), (30, False, False)]


@pytest.fixture
async def history(env, monkeypatch):
    """Dois dias de histórico conhecido (horas contadas a partir de START)."""
    factory = env["factory"]
    async with factory() as session:
        session.add_all([
            incident(at(1), [1]),
            incident(at(2), [1, 2], degraded=True),
            incident(at(26), [3]),
            incident(at(27), [1], test=True),
            incident(at(-1), [1]),  # antes do período
            link_event("device_offline", at(-2), "o0"),  # offline desde antes do período
            link_event("device_online", at(1), "o1"),
            link_event("device_offline", at(30), "o2"),
            link_event("device_online", at(30.5), "o3"),
        ])
        await session.commit()
    # Retratos: degradada de 3 h a 5 h; zona 2 em falha de 4 h a 10 h; teste degradado às 20 h.
    for seq, (hours, degraded, fault, test) in enumerate([
            (3, True, None, False), (4, True, 2, False), (5, False, 2, False),
            (10, False, None, False), (20, True, None, True), (21, False, None, True)], start=1):
        monkeypatch.setattr(handlers, "utcnow", lambda h=hours: at(h))
        async with factory() as session:
            await handlers.handle_state(session, state(seq, degraded, fault, test))
    return factory


async def stats(factory, **overrides):
    args = {"device_id": DEVICE, "zone": None, "start": START, "end": END, "include_test": False,
            "now": NOW} | overrides
    async with factory() as session:
        return await calcular_estatisticas(session, **args)


async def test_state_reports_log_only_condition_changes(history) -> None:
    async with history() as session:
        rows = (await session.execute(
            select(ConditionChange.condition, ConditionChange.zone, ConditionChange.active,
                   ConditionChange.test).order_by(ConditionChange.id))).all()
    assert [tuple(r) for r in rows] == [
        ("degraded", None, True, False),
        ("fault", 2, True, False),
        ("degraded", None, False, False),
        ("fault", 2, False, False),
        ("degraded", None, True, True),
        ("degraded", None, False, True)]


async def test_statistics_without_test_data(history) -> None:  # RF-24, D-023, D-024
    result = await stats(history)
    assert (result.triggers, result.degraded_triggers, result.degraded_ratio) == (3, 1, 0.3333)
    assert result.hidden_test_triggers == 1
    assert [(z.zone, z.triggers, z.degraded_triggers) for z in result.by_zone] == [
        (1, 2, 1), (2, 1, 1), (3, 1, 0), (4, 0, 0)]
    assert result.top_zones == [1, 2, 3]
    assert result.degraded_s == 2 * 3600  # 3 h → 5 h; o trecho de teste fica de fora
    assert result.by_zone[1].fault_s == 6 * 3600  # zona 2: 4 h → 10 h
    assert result.offline_s == int(1.5 * 3600)  # 0 h → 1 h e 30 h → 30,5 h
    assert result.bucket == "hour" and len(result.series) == 48
    assert sum(b.triggers for b in result.series) == 3
    assert result.series[2].triggers == 1 and result.series[2].degraded_triggers == 1


async def test_statistics_with_test_data(history) -> None:
    result = await stats(history, include_test=True)
    assert result.triggers == 4 and result.hidden_test_triggers == 0
    assert result.degraded_s == 3 * 3600  # soma 20 h → 21 h do retrato de teste
    assert result.top_zones == [1, 2, 3]


async def test_zone_filter_keeps_central_times(history) -> None:
    result = await stats(history, zone=1)
    assert result.triggers == 2 and [z.zone for z in result.by_zone] == [1]
    assert result.degraded_s == 2 * 3600 and result.offline_s == int(1.5 * 3600)


async def test_day_buckets_and_future_end(history) -> None:
    result = await stats(history, end=START + timedelta(days=3), now=at(29))
    assert result.bucket == "day" and len(result.series) == 3
    assert [b.triggers for b in result.series] == [2, 1, 0]
    assert result.offline_s == 3600  # o offline de 30 h ainda não aconteceu em "now"


async def test_consultar_eventos_filters(history) -> None:
    async with history() as session:
        offline = await consultar_eventos(session, device_id=DEVICE, type_="device_offline",
                                          start=START, end=END)
        assert [e.event_uid for e in offline] == ["o2"]
        assert await consultar_eventos(session, zone=3) == []


# --- API --------------------------------------------------------------------------------------

async def test_stats_api_defaults_and_errors(history) -> None:
    async with client() as c:
        await login(c, "ana", ADMIN_PW)
        default = await c.get("/api/stats", params={"device_id": DEVICE})
        missing = await c.get("/api/stats", params={"device_id": "nao-existe"})
        inverted = await c.get("/api/stats", params={
            "device_id": DEVICE, "start": END.isoformat(), "end": START.isoformat()})
        naive = await c.get("/api/stats", params={"device_id": DEVICE,
                                                  "start": "2026-12-01T00:00:00"})
        too_long = await c.get("/api/stats", params={
            "device_id": DEVICE, "start": (END - timedelta(days=367)).isoformat(),
            "end": END.isoformat()})
        period = await c.get("/api/stats", params={
            "device_id": DEVICE, "start": START.isoformat(), "end": END.isoformat(), "zone": 2})
    assert default.status_code == 200
    body = default.json()
    assert body["include_test"] is False and body["bucket"] == "day"
    assert datetime.fromisoformat(body["end"]) - datetime.fromisoformat(body["start"]) == \
        timedelta(days=7)
    assert missing.status_code == 404
    assert [r.status_code for r in (inverted, naive, too_long)] == [422, 422, 422]
    assert period.json()["triggers"] == 1 and period.json()["by_zone"][0]["fault_s"] == 6 * 3600


async def test_events_api_filters(history) -> None:
    async with client() as c:
        await login(c, "ana", ADMIN_PW)
        response = await c.get("/api/events", params={
            "device_id": DEVICE, "type": "device_online", "start": START.isoformat(),
            "end": END.isoformat()})
        invalid = await c.get("/api/events", params={"type": "qualquer"})
    assert [e["event_uid"] for e in response.json()] == ["o3", "o1"]
    assert invalid.status_code == 422


async def test_device_overview_still_reports_last_condition(history) -> None:
    async with history() as session:
        device = await session.get(Device, DEVICE)
        assert device.degraded is False


# --- retratos de teste e reais misturados (D-024) --------------------------------------------

@pytest.mark.parametrize(("reports", "without_tests", "with_tests"), [
    (MIXED_REPORTS, 600, 600),
    # real ativo → teste ativo → real ativo → real inativo: o trecho de teste não conta
    ([(0, False, False), (10, True, False), (20, True, True), (30, True, False),
      (40, False, False)], 1200, 1800),
    # caminho inverso: teste ativo → real ativo → teste inativo → real inativo
    ([(0, False, True), (10, True, True), (20, True, False), (30, False, True),
      (40, False, False)], 600, 1200),
], ids=["real-teste-real", "teste-no-meio", "inverso"])
async def test_test_reports_never_extend_real_time(env, monkeypatch, reports, without_tests,
                                                    with_tests) -> None:
    await record_reports(env["factory"], monkeypatch, reports)
    for minutes in (50, 60):  # depois do último retrato inativo, o tempo não cresce
        end = START + timedelta(minutes=minutes)
        clean = await stats(env["factory"], end=end)
        full = await stats(env["factory"], end=end, include_test=True)
        assert (clean.degraded_s, clean.by_zone[1].fault_s) == (without_tests, without_tests)
        assert (full.degraded_s, full.by_zone[1].fault_s) == (with_tests, with_tests)


async def test_switch_between_test_and_real_is_logged_only_while_active(env, monkeypatch) -> None:
    await record_reports(env["factory"], monkeypatch, [
        (0, False, False), (5, False, True), (10, True, True), (20, True, False),
        (30, False, False)])
    async with env["factory"]() as session:
        rows = (await session.execute(
            select(ConditionChange.active, ConditionChange.test)
            .where(ConditionChange.condition == "degraded").order_by(ConditionChange.id))).all()
    assert [tuple(r) for r in rows] == [(True, True), (True, False), (False, False)]
