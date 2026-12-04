"""Casos de uso dos comandos: criar e publicar, aplicar respostas e encerrar os vencidos."""

import logging
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts.mqtt_v1 import CommandMessage, CommandResultMessage, CommandType
from app.modules.commands.models import PENDING_STATUSES, Command
from app.modules.commands.rules import GATEWAY_SILENT, CommandStatus, apply_result
from app.modules.devices.models import Device

log = logging.getLogger(__name__)

COMMAND_VALIDITY = timedelta(seconds=15)  # D-015

# Publica (tópico, payload) com QoS 1 sem retenção; levanta exceção se o broker estiver fora.
Publisher = Callable[[str, str], Awaitable[None]]


class CommandError(Exception):
    """Erro de regra de negócio que o router converte em resposta HTTP."""


class DeviceNotFound(CommandError):
    pass


class CommandIdConflict(CommandError):
    pass


class PendingCommandExists(CommandError):
    def __init__(self, pending_cmd_id: UUID) -> None:
        super().__init__(str(pending_cmd_id))
        self.pending_cmd_id = pending_cmd_id


class BrokerUnavailable(CommandError):
    pass


async def _pending_for(session: AsyncSession, device_id: str) -> Command | None:
    return await session.scalar(
        select(Command).where(Command.device_id == device_id,
                              Command.status.in_(PENDING_STATUSES)))


async def create_command(session: AsyncSession, *, device_id: str, cmd_id: UUID,
                         type_: CommandType, requested_by: str, now: datetime,
                         topic: str, publish: Publisher) -> tuple[Command, bool]:
    """Cria e publica o comando. Devolve (comando, criado_agora).

    Idempotente pelo cmd_id: repetir o mesmo pedido devolve o comando existente sem publicar de
    novo (RF-19). O registro só é confirmado no banco depois que o broker aceitou a publicação.
    """
    existing = await session.get(Command, cmd_id)
    if existing is not None:
        if existing.device_id != device_id or existing.type != type_:
            raise CommandIdConflict(str(cmd_id))
        return existing, False

    if await session.get(Device, device_id) is None:
        raise DeviceNotFound(device_id)
    pending = await _pending_for(session, device_id)
    if pending is not None:
        raise PendingCommandExists(pending.cmd_id)

    command = Command(cmd_id=cmd_id, device_id=device_id, type=type_,
                      status=CommandStatus.PENDING, requested_by=requested_by,
                      issued_at=now, expires_at=now + COMMAND_VALIDITY)
    session.add(command)
    try:
        await session.flush()  # o índice único parcial barra uma corrida entre dois pedidos
    except IntegrityError:
        await session.rollback()
        pending = await _pending_for(session, device_id)
        raise PendingCommandExists(pending.cmd_id if pending else cmd_id) from None

    message = CommandMessage(cmd_id=cmd_id, type=type_, issued_at=command.issued_at,
                             expires_at=command.expires_at, requested_by=requested_by)
    try:
        await publish(topic, message.to_payload())
    except Exception as exc:
        await session.rollback()
        raise BrokerUnavailable(str(exc)) from exc
    await session.commit()
    log.info("comando %s %s publicado para %s", cmd_id, type_, device_id)
    return command, True


async def apply_command_result(session: AsyncSession, msg: CommandResultMessage,
                               now: datetime) -> Command | None:
    """Aplica uma resposta do gateway/central. Devolve o comando se ele mudou."""
    command = await session.get(Command, msg.cmd_id, with_for_update=True)
    if command is None or command.device_id != msg.device_id:
        log.warning("cmd_result para comando desconhecido %s de %s", msg.cmd_id, msg.device_id)
        return None
    transition = apply_result(CommandStatus(command.status), msg.stage, msg.outcome)
    if transition is None:
        return None
    command.status = transition.status
    command.reason = msg.reason
    if transition.forwarded and command.forwarded_at is None:
        command.forwarded_at = now
    if transition.completed:
        command.completed_at = now
        command.central_state = msg.central_state
    return command


async def expire_overdue(session: AsyncSession, now: datetime) -> list[tuple[str, UUID]]:
    """Encerra como NO_RESPONSE os comandos sem resultado após a validade (D-015)."""
    result = await session.execute(
        update(Command)
        .where(Command.status.in_(PENDING_STATUSES), Command.expires_at <= now)
        .values(status=CommandStatus.NO_RESPONSE, reason=GATEWAY_SILENT, completed_at=now)
        .returning(Command.device_id, Command.cmd_id)
    )
    expired = [(row.device_id, row.cmd_id) for row in result]
    await session.commit()
    return expired
