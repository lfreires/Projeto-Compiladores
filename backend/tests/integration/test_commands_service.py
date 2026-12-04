"""Serviço de comandos contra um PostgreSQL real (FT-002)."""

import asyncio
import json
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.contracts.mqtt_v1 import CommandResultMessage, CommandType
from app.core.db import utcnow
from app.modules.commands import service
from app.modules.commands.models import Command
from app.modules.devices.models import Device
from tests.integration.conftest import requires_database

pytestmark = requires_database

DEVICE = "central-it"
TOPIC = f"perimeter/v1/{DEVICE}/cmd"


class FakeBroker:
    def __init__(self, online: bool = True) -> None:
        self.online = online
        self.published: list[tuple[str, str]] = []

    async def publish(self, topic: str, payload: str) -> None:
        if not self.online:
            raise ConnectionError("broker fora do ar")
        self.published.append((topic, payload))


@pytest.fixture
async def device(session_factory) -> str:
    async with session_factory() as session:
        session.add(Device(id=DEVICE, created_at=utcnow()))
        await session.commit()
    return DEVICE


async def create(session_factory, broker, cmd_id=None, type_=CommandType.ARM, device=DEVICE,
                 now=None):
    async with session_factory() as session:
        return await service.create_command(
            session, device_id=device, cmd_id=cmd_id or uuid.uuid4(), type_=type_,
            requested_by="painel", now=now or utcnow(), topic=TOPIC, publish=broker.publish)


def result(cmd_id, stage, outcome, **extra) -> CommandResultMessage:
    return CommandResultMessage.model_validate({
        "schema": "perimeter.cmd_result/1", "device_id": DEVICE, "boot_id": 1, "seq": 1,
        "ts": None, "uptime_ms": 0, "origin": "debug", "test": True,
        "cmd_id": str(cmd_id), "stage": stage, "outcome": outcome, **extra})


async def apply(session_factory, msg):
    async with session_factory() as session:
        command = await service.apply_command_result(session, msg, utcnow())
        await session.commit()
        return command


async def load(session_factory, cmd_id) -> Command:
    async with session_factory() as session:
        return await session.get(Command, cmd_id)


async def test_create_publishes_once_with_15s_validity(session_factory, device) -> None:
    broker = FakeBroker()
    command, created = await create(session_factory, broker)
    assert created and command.status == "PENDING"
    assert command.expires_at - command.issued_at == timedelta(seconds=15)  # D-015
    assert len(broker.published) == 1 and broker.published[0][0] == TOPIC


async def test_same_cmd_id_is_idempotent(session_factory, device) -> None:  # CA-6
    broker, cmd_id = FakeBroker(), uuid.uuid4()
    await create(session_factory, broker, cmd_id)
    again, created = await create(session_factory, broker, cmd_id)
    assert not created and again.cmd_id == cmd_id
    assert len(broker.published) == 1


async def test_reused_cmd_id_for_other_request_is_conflict(session_factory, device) -> None:
    broker, cmd_id = FakeBroker(), uuid.uuid4()
    await create(session_factory, broker, cmd_id)
    with pytest.raises(service.CommandIdConflict):
        await create(session_factory, broker, cmd_id, type_=CommandType.DISARM)


async def test_second_command_while_pending_is_refused(session_factory, device) -> None:  # CA-9
    broker = FakeBroker()
    first, _ = await create(session_factory, broker)
    with pytest.raises(service.PendingCommandExists) as error:
        await create(session_factory, broker)
    assert error.value.pending_cmd_id == first.cmd_id


async def test_broker_down_creates_nothing(session_factory, device) -> None:
    cmd_id = uuid.uuid4()
    with pytest.raises(service.BrokerUnavailable):
        await create(session_factory, FakeBroker(online=False), cmd_id)
    assert await load(session_factory, cmd_id) is None


async def test_unknown_device(session_factory, device) -> None:
    with pytest.raises(service.DeviceNotFound):
        await create(session_factory, FakeBroker(), device="central-xx")


async def test_full_cycle_forwarded_then_confirmed(session_factory, device) -> None:  # CA-1
    command, _ = await create(session_factory, FakeBroker())
    await apply(session_factory, result(command.cmd_id, "RECEIVED", "FORWARDED"))
    forwarded = await load(session_factory, command.cmd_id)
    assert forwarded.status == "FORWARDED" and forwarded.forwarded_at is not None
    await apply(session_factory, result(command.cmd_id, "COMPLETED", "CONFIRMED",
                                        central_state="ARMADA"))
    done = await load(session_factory, command.cmd_id)
    assert (done.status, done.central_state) == ("CONFIRMED", "ARMADA")
    assert done.completed_at is not None


async def test_refusal_keeps_reason(session_factory, device) -> None:  # CA-3
    command, _ = await create(session_factory, FakeBroker())
    await apply(session_factory, result(command.cmd_id, "COMPLETED", "REFUSED",
                                        reason="debug_refused", central_state="ARMADA"))
    refused = await load(session_factory, command.cmd_id)
    assert (refused.status, refused.reason) == ("REFUSED", "debug_refused")


async def test_terminal_frees_the_device_for_a_new_command(session_factory, device) -> None:
    broker = FakeBroker()
    command, _ = await create(session_factory, broker)
    await apply(session_factory, result(command.cmd_id, "RECEIVED", "EXPIRED", reason="expired"))
    _, created = await create(session_factory, broker)
    assert created


async def test_overdue_commands_become_no_response(session_factory, device) -> None:  # CA-5
    command, _ = await create(session_factory, FakeBroker(),
                              now=utcnow() - timedelta(seconds=20))
    async with session_factory() as session:
        expired = await service.expire_overdue(session, utcnow())
    assert expired == [(DEVICE, command.cmd_id)]
    late = await load(session_factory, command.cmd_id)
    assert (late.status, late.reason) == ("NO_RESPONSE", "gateway_silent")
    # Resposta atrasada depois do encerramento não muda o resultado.
    assert await apply(session_factory, result(command.cmd_id, "COMPLETED", "CONFIRMED")) is None
    assert (await load(session_factory, command.cmd_id)).status == "NO_RESPONSE"


async def test_result_for_unknown_command_is_ignored(session_factory, device) -> None:
    assert await apply(session_factory, result(uuid.uuid4(), "RECEIVED", "FORWARDED")) is None
    async with session_factory() as session:
        assert (await session.scalars(select(Command))).all() == []


async def test_immediate_response_is_not_lost(session_factory, device) -> None:
    """A resposta do gateway pode chegar antes de a API responder (revisão: item 1)."""

    class InstantGateway(FakeBroker):
        async def publish(self, topic: str, payload: str) -> None:
            await super().publish(topic, payload)
            cmd_id = json.loads(payload)["cmd_id"]
            assert await apply(session_factory, result(cmd_id, "RECEIVED", "FORWARDED"))
            assert await apply(session_factory, result(cmd_id, "COMPLETED", "CONFIRMED",
                                                       central_state="ARMADA"))

    command, created = await create(session_factory, InstantGateway())
    assert created
    assert (await load(session_factory, command.cmd_id)).status == "CONFIRMED"


async def test_concurrent_requests_with_same_cmd_id(session_factory, device,
                                                    monkeypatch) -> None:  # revisão: item 4
    """Dois pedidos simultâneos e iguais: um cria, o outro recebe o mesmo comando (sem 409)."""
    original = service._pending_for
    both_checked = asyncio.Barrier(2)

    async def slow_pending_for(session, device_id):
        found = await original(session, device_id)
        await both_checked.wait()  # os dois passam das verificações antes de qualquer gravação
        return found

    monkeypatch.setattr(service, "_pending_for", slow_pending_for)
    broker, cmd_id = FakeBroker(), uuid.uuid4()
    outcomes = await asyncio.gather(create(session_factory, broker, cmd_id),
                                    create(session_factory, broker, cmd_id))
    assert sorted(created for _, created in outcomes) == [False, True]
    assert {command.cmd_id for command, _ in outcomes} == {cmd_id}
    assert len(broker.published) == 1


async def test_broker_failure_after_commit_removes_the_command(session_factory, device) -> None:
    cmd_id = uuid.uuid4()
    with pytest.raises(service.BrokerUnavailable):
        await create(session_factory, FakeBroker(online=False), cmd_id)
    assert await load(session_factory, cmd_id) is None
    _, created = await create(session_factory, FakeBroker())  # a central não ficou bloqueada
    assert created
