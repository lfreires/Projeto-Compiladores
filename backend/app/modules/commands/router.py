from datetime import datetime
from typing import Self
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, computed_field, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.contracts.mqtt_v1 import CommandType
from app.core.bus import bus
from app.core.config import get_settings
from app.core.db import get_session, utcnow
from app.modules.commands import service
from app.modules.commands.models import Command
from app.modules.commands.rules import TERMINAL, CommandStatus

router = APIRouter(prefix="/api", tags=["commands"])

# Quem pede o comando. Na FT-003 passa a ser o usuário autenticado.
REQUESTED_BY = "painel"


class CommandCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cmd_id: UUID
    type: CommandType
    confirm: bool = False

    @model_validator(mode="after")
    def _disarm_requires_confirmation(self) -> Self:
        if self.type is CommandType.DISARM and not self.confirm:
            raise ValueError("DISARM exige confirm: true")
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
                        404: {"description": "Central inexistente"},
                        409: {"model": CommandConflict},
                        503: {"description": "Broker indisponível; nada criado"}})
async def create_command(device_id: str, body: CommandCreate, response: Response,
                         session: AsyncSession = Depends(get_session),
                         publish: service.Publisher = Depends(get_publisher)) -> Command:
    topic = f"{get_settings().mqtt_topic_root}/{device_id}/cmd"
    try:
        command, created = await service.create_command(
            session, device_id=device_id, cmd_id=body.cmd_id, type_=body.type,
            requested_by=REQUESTED_BY, now=utcnow(), topic=topic, publish=publish)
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
        bus.publish("command", device_id=device_id, cmd_id=str(command.cmd_id))
    else:
        response.status_code = status.HTTP_200_OK
    return command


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
