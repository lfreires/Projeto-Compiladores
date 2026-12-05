"""Consultas e estatísticas do histórico (RF-21, RF-23, RF-24, RF-31).

`consultar_eventos` e `calcular_estatisticas` são também as funções que o agente de IA usará
(FT-007). Cada número tem a consulta SQL equivalente em docs/architecture/STATISTICS.md.
"""

from bisect import bisect_right
from collections.abc import Sequence
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.devices.models import Device
from app.modules.events.models import Event
from app.modules.incidents.models import Incident
from app.modules.stats.models import CONDITION_DEGRADED, CONDITION_FAULT, ConditionChange
from app.modules.stats.schemas import STATS_TIMEZONE, StatsBucket, StatsOut, ZoneStats

ZONES = (1, 2, 3, 4)
HOURLY_UP_TO = timedelta(hours=48)  # D-025: até 48 h, intervalos de 1 hora; acima, de 1 dia
OFFLINE, ONLINE = "device_offline", "device_online"


class DeviceNotFound(Exception):
    pass


# --- funções puras ---------------------------------------------------------------------------

def active_seconds(initial: bool, changes: Sequence[tuple[datetime, bool]], start: datetime,
                   end: datetime) -> int:
    """Segundos em que uma condição esteve ativa entre start e end.

    `initial` é o valor em `start`; `changes` são as viradas (horário, novo valor) em ordem,
    todas dentro de [start, end).
    """
    if end <= start:
        return 0
    total = timedelta()
    active, since = initial, start
    for at, value in changes:
        if active and not value:
            total += at - since
        elif not active and value:
            since = at
        active = value
    if active:
        total += end - since
    return int(total.total_seconds())


def bucket_kind(start: datetime, end: datetime) -> str:
    return "hour" if end - start <= HOURLY_UP_TO else "day"


def bucket_starts(start: datetime, end: datetime, kind: str) -> list[datetime]:
    """Inícios dos intervalos que cobrem [start, end), alinhados no fuso de São Paulo."""
    tz = ZoneInfo(STATS_TIMEZONE)
    local = start.astimezone(tz)
    starts: list[datetime] = []
    if kind == "hour":
        current = local.replace(minute=0, second=0, microsecond=0)
        while current < end:
            starts.append(current)
            current = (current + timedelta(hours=1)).astimezone(tz)
    else:
        day = local.date()
        current = datetime.combine(day, time(0), tzinfo=tz)
        while current < end:
            starts.append(current)
            day += timedelta(days=1)
            current = datetime.combine(day, time(0), tzinfo=tz)
    return starts


# --- consultas -------------------------------------------------------------------------------

async def consultar_eventos(session: AsyncSession, *, device_id: str | None = None,
                            zone: int | None = None, type_: str | None = None,
                            start: datetime | None = None, end: datetime | None = None,
                            include_test: bool = True, limit: int = 50) -> list[Event]:
    """Eventos mais recentes primeiro, com os filtros do histórico."""
    query = select(Event).order_by(Event.received_at.desc(), Event.id.desc()).limit(limit)
    if device_id:
        query = query.where(Event.device_id == device_id)
    if zone is not None:
        query = query.where(Event.zone == zone)
    if type_:
        query = query.where(Event.type == type_)
    if start is not None:
        query = query.where(Event.received_at >= start)
    if end is not None:
        query = query.where(Event.received_at < end)
    if not include_test:
        query = query.where(Event.test.is_(False))
    return list((await session.scalars(query)).all())


async def _offline_seconds(session: AsyncSession, device_id: str, start: datetime,
                           end: datetime) -> int:
    kinds = (OFFLINE, ONLINE)
    base = select(Event.type, Event.received_at).where(Event.device_id == device_id,
                                                       Event.type.in_(kinds))
    before = await session.execute(base.where(Event.received_at < start)
                                   .order_by(Event.received_at.desc(), Event.id.desc()).limit(1))
    last = before.first()
    rows = await session.execute(base.where(Event.received_at >= start, Event.received_at < end)
                                 .order_by(Event.received_at, Event.id))
    changes = [(at, kind == OFFLINE) for kind, at in rows.all()]
    return active_seconds(last is not None and last.type == OFFLINE, changes, start, end)


async def _condition_seconds(session: AsyncSession, device_id: str, condition: str,
                             zone: int | None, start: datetime, end: datetime,
                             include_test: bool) -> int:
    """Segundos com a condição ativa. Sem testes, um trecho vindo de retrato de teste vale como
    inativo: as linhas de teste não são apagadas, senão o fim de um trecho real se perderia."""
    base = select(ConditionChange.active, ConditionChange.test, ConditionChange.at).where(
        ConditionChange.device_id == device_id, ConditionChange.condition == condition,
        ConditionChange.zone.is_(None) if zone is None else ConditionChange.zone == zone)

    def counts(active: bool, test: bool) -> bool:
        return active and (include_test or not test)

    before = await session.execute(base.where(ConditionChange.at < start)
                                   .order_by(ConditionChange.at.desc(), ConditionChange.id.desc())
                                   .limit(1))
    last = before.first()
    rows = await session.execute(base.where(ConditionChange.at >= start, ConditionChange.at < end)
                                 .order_by(ConditionChange.at, ConditionChange.id))
    changes = [(at, counts(active, test)) for active, test, at in rows.all()]
    return active_seconds(last is not None and counts(last.active, last.test), changes, start,
                          end)


async def calcular_estatisticas(session: AsyncSession, *, device_id: str, zone: int | None,
                                start: datetime, end: datetime, include_test: bool,
                                now: datetime) -> StatsOut:
    """Disparos (incidentes, D-023), degradação, falha e offline de uma central no período."""
    if await session.get(Device, device_id) is None:
        raise DeviceNotFound(device_id)
    horizon = min(end, now)  # o futuro não conta tempo

    rows = (await session.execute(
        select(Incident.opened_at, Incident.zones, Incident.degraded, Incident.test)
        .where(Incident.device_id == device_id, Incident.opened_at >= start,
               Incident.opened_at < end))).all()
    hidden = 0 if include_test else sum(1 for r in rows if r.test and (zone is None
                                                                       or zone in r.zones))
    rows = [r for r in rows if include_test or not r.test]
    chosen = [r for r in rows if zone is None or zone in r.zones]

    zones = (zone,) if zone is not None else ZONES
    by_zone = []
    for z in zones:
        with_zone = [r for r in rows if z in r.zones]
        by_zone.append(ZoneStats(
            zone=z, triggers=len(with_zone),
            degraded_triggers=sum(1 for r in with_zone if r.degraded),
            fault_s=await _condition_seconds(session, device_id, CONDITION_FAULT, z, start,
                                             horizon, include_test)))
    ranked = sorted((s for s in by_zone if s.triggers), key=lambda s: (-s.triggers, s.zone))

    kind = bucket_kind(start, end)
    starts = bucket_starts(start, end, kind)
    series = [StatsBucket(start=s, triggers=0, degraded_triggers=0) for s in starts]
    for r in chosen:
        bucket = series[bisect_right(starts, r.opened_at) - 1]
        bucket.triggers += 1
        bucket.degraded_triggers += int(r.degraded)

    triggers = len(chosen)
    degraded = sum(1 for r in chosen if r.degraded)
    return StatsOut(
        device_id=device_id, zone=zone, start=start, end=end, include_test=include_test,
        bucket=kind, timezone=STATS_TIMEZONE, triggers=triggers, degraded_triggers=degraded,
        degraded_ratio=round(degraded / triggers, 4) if triggers else None,
        degraded_s=await _condition_seconds(session, device_id, CONDITION_DEGRADED, None, start,
                                            horizon, include_test),
        offline_s=await _offline_seconds(session, device_id, start, horizon),
        by_zone=by_zone, top_zones=[s.zone for s in ranked], series=series,
        hidden_test_triggers=hidden)
