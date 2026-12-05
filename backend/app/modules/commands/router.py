from datetime import datetime
from typing import Self
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts.mqtt_v1 import CommandType
from app.core.bus import bus
from app.core.config import get_settings
from app.core.db import get_session, utcnow
from app.modules.auth import service as auth
from app.modules.auth.deps import client_ip, current_user, get_limiter
from app.modules.auth.limiter import AttemptLimiter, ip_key, user_key
from app.modules.auth.models import User
from app.modules.auth.passwords import MAX_PASSWORD_LENGTH
from app.modules.auth.router import TooManyAttempts, too_many_attempts
from app.modules.commands import service
from app.modules.commands.models import Command
from app.modules.commands.rules import TERMINAL, CommandStatus

router = APIRouter(prefix="/api", tags=["commands"])

class CommandCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cmd_id: UUID
    type: CommandType
    confirm: bool = False
    # Senha do próprio usuário, exigida no desarme (D-021). Ignorada no arme; nunca guardada.
    password: str | None = Field(default=None, max_length=MAX_PASSWORD_LENGTH)

    @model_validator(mode="after")
    def _disarm_requires_confirmation(self) -> Self:
        if self.type is CommandType.DISARM and not self.confirm:
            raise ValueError("DISARM exige confirm: true")
        if self.type is CommandType.DISARM and not self.password:
            raise ValueError("DISARM exige password")
        return self


class CommandOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    cmd_id: UUID
    device_id: str
    type: CommandType
    status: CommandStatus
    reason: str | None
    requested_by: str
    issued_at: datetime
    expires_at: datetime
    forwarded_at: datetime | None
    completed_at: datetime | None
    central_state: str | None

    @computed_field
    @property
    def terminal(self) -> bool:
        return self.status in TERMINAL


class CommandConflict(BaseModel):
    detail: str
    pending_cmd_id: UUID | None = None


def get_publisher() -> service.Publisher:
    """Publicador MQTT do consumidor em execução (substituído nos testes)."""
    from app.main import listener  # import tardio: evita ciclo main -> router -> main

    return listener.publish


@router.post("/devices/{device_id}/commands", response_model=CommandOut,
             status_code=status.HTTP_201_CREATED,
             responses={200: {"model": CommandOut, "description": "Mesmo cmd_id: já existente"},
                        403: {"description": "Senha errada no desarme; nada criado"},
                        404: {"description": "Central inexistente"},
                        409: {"model": CommandConflict},
                        429: {"model": TooManyAttempts},
                        503: {"description": "Broker indisponível; nada criado"}})
async def create_command(device_id: str, body: CommandCreate, request: Request,
                         response: Response, user: User = Depends(current_user),
                         session: AsyncSession = Depends(get_session),
                         limiter: AttemptLimiter = Depends(get_limiter),
                         publish: service.Publisher = Depends(get_publisher)) -> Command:
    if body.type is CommandType.DISARM:
        refused = await _check_disarm_password(session, limiter, user, body, client_ip(request),
                                               device_id)
        if refused is not None:
            return refused
    topic = f"{get_settings().mqtt_topic_root}/{device_id}/cmd"
    try:
        command, created = await service.create_command(
            session, device_id=device_id, cmd_id=body.cmd_id, type_=body.type,
            requested_by=user.username, now=utcnow(), topic=topic, publish=publish)
    except service.DeviceNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "central não encontrada") from None
    except service.PendingCommandExists as exc:
        return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={
            "detail": "Já existe um comando pendente para esta central.",
            "pending_cmd_id": str(exc.pending_cmd_id)})
    except service.CommandIdConflict:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "cmd_id já usado para outro pedido") from None
    except service.BrokerUnavailable:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "broker indisponível; comando não enviado") from None
    if created:
        auth.audit(session, "command", username=user.username, success=True,
                   source_ip=client_ip(request), now=utcnow(), target=device_id,
                   detail={"type": body.type.value, "cmd_id": str(command.cmd_id)})
        await session.commit()
        bus.publish("command", device_id=device_id, cmd_id=str(command.cmd_id))
    else:
        response.status_code = status.HTTP_200_OK
    return command


async def _check_disarm_password(session: AsyncSession, limiter: AttemptLimiter, user: User,
                                 body: CommandCreate, ip: str | None,
                                 device_id: str) -> JSONResponse | None:
    """Confirmação autenticada do desarme (RF-20, D-021): resposta de recusa, ou None se ok."""
    keys = (user_key(user.username), ip_key(ip))
    wait = limiter.begin(*keys)
    if wait:
        return too_many_attempts(wait)
    try:
        correct = auth.verify_user_password(user, body.password or "")
    except BaseException:
        limiter.end(*keys, failed=False)  # erro do servidor não é senha errada
        raise
    limiter.end(*keys, failed=not correct)
    if correct:
        return None
    auth.audit(session, "disarm_password_failed", username=user.username, success=False,
               source_ip=ip, now=utcnow(), target=device_id, detail={"cmd_id": str(body.cmd_id)})
    await session.commit()
    return JSONResponse(status_code=status.HTTP_403_FORBIDDEN,
                        content={"detail": "Senha incorreta."})


@router.get("/devices/{device_id}/commands", response_model=list[CommandOut])
async def list_commands(device_id: str, limit: int = Query(10, ge=1, le=100),
                        session: AsyncSession = Depends(get_session)) -> list[Command]:
    query = (select(Command).where(Command.device_id == device_id)
             .order_by(Command.issued_at.desc()).limit(limit))
    return list((await session.scalars(query)).all())


@router.get("/commands/{cmd_id}", response_model=CommandOut)
async def get_command(cmd_id: UUID, session: AsyncSession = Depends(get_session)) -> Command:
    command = await session.get(Command, cmd_id)
    if command is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "comando não encontrado")
    return command
