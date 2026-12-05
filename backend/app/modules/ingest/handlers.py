"""Processamento de cada mensagem recebida dos dispositivos.

Cada handler roda em uma única transação. As mensagens chegam em sequência (um único
consumidor MQTT), então não há disputa entre handlers.
"""

import asyncio
import logging
import uuid
from datetime import datetime

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts.mqtt_v1 import (
    CommandResultMessage,
    DiagMessage,
    EventMessage,
    StateMessage,
    StatusMessage,
)
from app.core.bus import bus
from app.core.db import utcnow
from app.modules.commands.service import apply_command_result
from app.modules.devices.models import Device, ZoneStatus
from app.modules.events.models import Event
from app.modules.incidents.rules import Action, notifies
from app.modules.incidents.service import apply_event
from app.modules.notifications.email import AlertContent
from app.modules.notifications.service import dispatch_alert
from app.modules.stats.models import CONDITION_DEGRADED, CONDITION_FAULT, ConditionChange

log = logging.getLogger(__name__)

# Referências às tarefas de envio: evita que o coletor de lixo as cancele no meio.
_background: set[asyncio.Task[None]] = set()


async def _touch_device(session: AsyncSession, device_id: str, now: datetime) -> Device:
    """Garante que o dispositivo existe e marca a última vez em que foi visto."""
    await session.execute(
        insert(Device).values(id=device_id, created_at=now).on_conflict_do_nothing()
    )
    device = await session.get(Device, device_id, with_for_update=True)
    device.last_seen_at = now
    return device


async def handle_event(session: AsyncSession, msg: EventMessage) -> None:
    now = utcnow()
    await _touch_device(session, msg.device_id, now)

    event_id = await session.scalar(
        insert(Event)
        .values(
            event_uid=msg.uid, device_id=msg.device_id, boot_id=msg.boot_id, seq=msg.seq,
            type=msg.type, zone=msg.zone, zone_state=msg.zone_state,
            central_state=msg.central_state, degraded=msg.degraded, fault_code=msg.fault_code,
            reason=msg.reason, origin=msg.origin, test=msg.test, device_ts=msg.ts,
            received_at=now, payload=msg.model_dump(mode="json", by_alias=True),
        )
        .on_conflict_do_nothing(index_elements=[Event.event_uid])
        .returning(Event.id)
    )
    if event_id is None:
        # Reentrega do QoS 1: já processado. Só confirma que o dispositivo está vivo.
        await session.commit()
        log.info("evento duplicado ignorado: %s", msg.uid)
        return

    action, incident = await apply_event(session, msg, now)
    if incident is not None:
        event = await session.get(Event, event_id)
        event.incident_id = incident.id
    await session.commit()

    log.info("evento %s: %s zona=%s estado=%s -> incidente %s (%s)", msg.uid, msg.type,
             msg.zone, msg.zone_state, incident.id if incident else None, action)
    bus.publish("event", device_id=msg.device_id)

    if incident is not None and notifies(action):
        content = AlertContent(
            device_id=msg.device_id, incident_id=incident.id,
            kind="opened" if action is Action.OPEN else "zone_added",
            trigger_zone=msg.zone, incident_zones=list(incident.zones),
            zone_state=msg.zone_state, central_state=msg.central_state,
            degraded=incident.degraded, reason=msg.reason, test=msg.test,
            occurred_at=msg.ts or now,
        )
        task = asyncio.create_task(dispatch_alert(content))
        _background.add(task)
        task.add_done_callback(_background.discard)


def _is_newer(device: Device, boot_id: int, seq: int) -> bool:
    if device.state_boot_id is None:
        return True
    return (boot_id, seq) > (device.state_boot_id, device.state_seq or 0)


def _log_condition(session: AsyncSession, device_id: str, zone: int | None, condition: str,
                   before: tuple[bool, bool | None], after: tuple[bool, bool],
                   now: datetime) -> None:
    """Anota a virada de degradação/falha (base do tempo degradado e em falha, FT-005).

    `before`/`after` são (ativa, teste). Com a condição ativa, a troca entre retrato de teste e
    real também é anotada: sem ela, a conta que exclui testes não saberia onde o trecho real
    termina ou recomeça.
    """
    (was_active, was_test), (active, test) = before, after
    if was_active != active or (active and was_test is not None and was_test != test):
        session.add(ConditionChange(device_id=device_id, zone=zone, condition=condition,
                                    active=active, test=test, at=now))


async def handle_state(session: AsyncSession, msg: StateMessage) -> None:
    now = utcnow()
    device = await _touch_device(session, msg.device_id, now)
    if not _is_newer(device, msg.boot_id, msg.seq):
        await session.commit()
        return

    previous_test = device.state_test
    _log_condition(session, device.id, None, CONDITION_DEGRADED,
                   (bool(device.degraded), previous_test), (msg.degraded, msg.test), now)
    device.central_state, device.degraded = msg.central_state, msg.degraded
    device.state_boot_id, device.state_seq = msg.boot_id, msg.seq
    device.state_origin, device.state_test = msg.origin, msg.test
    device.state_device_ts, device.state_received_at = msg.ts, now

    current = {z.zone: z for z in device.zones}
    for snap in msg.zones:
        row = current.get(snap.zone)
        if row is None:
            row = ZoneStatus(device_id=device.id, zone=snap.zone)
            device.zones.append(row)
        _log_condition(session, device.id, snap.zone, CONDITION_FAULT,
                       (bool(row.fault), previous_test), (snap.fault, msg.test), now)
        row.state, row.al, row.deg, row.fault = snap.state, snap.al, snap.deg, snap.fault
        row.sensor_a = snap.sensors.a if snap.sensors else None
        row.sensor_b = snap.sensors.b if snap.sensors else None
        row.updated_at = now
    await session.commit()
    bus.publish("state", device_id=msg.device_id)


async def handle_status(session: AsyncSession, msg: StatusMessage) -> None:
    now = utcnow()
    device = await _touch_device(session, msg.device_id, now)

    # LWT atrasado de um boot anterior não pode marcar offline um dispositivo já reiniciado.
    if not msg.online and device.boot_id is not None and msg.boot_id < device.boot_id:
        await session.commit()
        return

    changed = device.online != msg.online
    device.online = msg.online
    if msg.online:
        device.boot_id, device.fw_version = msg.boot_id, msg.fw_version
        device.reset_reason = msg.reset_reason
    if changed:
        device.online_changed_at = now
        session.add(Event(
            event_uid=f"backend:{uuid.uuid4()}", device_id=device.id, boot_id=msg.boot_id,
            type="device_online" if msg.online else "device_offline",
            reason=msg.reset_reason if msg.online else "lwt", origin="backend", test=False,
            received_at=now, payload=msg.model_dump(mode="json", by_alias=True),
        ))
    await session.commit()
    bus.publish("status", device_id=msg.device_id)


async def handle_diag(session: AsyncSession, msg: DiagMessage) -> None:
    device = await _touch_device(session, msg.device_id, utcnow())
    device.last_diag = msg.model_dump(mode="json", by_alias=True)
    await session.commit()
    bus.publish("diag", device_id=msg.device_id)


async def handle_cmd_result(session: AsyncSession, msg: CommandResultMessage) -> None:
    now = utcnow()
    await _touch_device(session, msg.device_id, now)
    command = await apply_command_result(session, msg, now)
    await session.commit()
    log.info("cmd_result %s %s/%s -> %s", msg.cmd_id, msg.stage, msg.outcome,
             command.status if command else "sem mudança")
    if command is not None:
        bus.publish("command", device_id=msg.device_id, cmd_id=str(msg.cmd_id))
