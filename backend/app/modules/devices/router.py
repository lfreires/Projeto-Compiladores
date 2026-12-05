from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_session, utcnow
from app.modules.auth.deps import current_user
from app.modules.auth.models import User
from app.modules.devices.models import Device
from app.modules.incidents.models import Incident
from app.modules.incidents.router import IncidentOut

router = APIRouter(prefix="/api/devices", tags=["devices"])


class ZoneOut(BaseModel):
    zone: int
    state: str
    al: bool
    deg: bool
    fault: bool
    sensor_a: bool | None
    sensor_b: bool | None
    updated_at: datetime


class DeviceOverview(BaseModel):
    id: str
    online: bool
    stale: bool
    last_seen_at: datetime | None
    online_changed_at: datetime | None
    fw_version: str | None
    boot_id: int | None
    reset_reason: str | None
    central_state: str | None
    degraded: bool | None
    state_origin: str | None
    state_test: bool | None
    state_received_at: datetime | None
    zones: list[ZoneOut]
    open_incident: IncidentOut | None
    diag: dict | None


def _is_stale(device: Device, now: datetime, stale_after_s: int) -> bool:
    """Desatualizado = offline ou silencioso por tempo demais (PDF, slide 30)."""
    if not device.online or device.last_seen_at is None:
        return True
    return now - device.last_seen_at > timedelta(seconds=stale_after_s)


async def _overview(session: AsyncSession, device: Device, user: User) -> DeviceOverview:
    incident = await session.scalar(
        select(Incident).where(Incident.device_id == device.id, Incident.status == "OPEN"))
    return DeviceOverview(
        id=device.id, online=device.online,
        stale=_is_stale(device, utcnow(), get_settings().stale_after_s),
        last_seen_at=device.last_seen_at, online_changed_at=device.online_changed_at,
        fw_version=device.fw_version, boot_id=device.boot_id, reset_reason=device.reset_reason,
        central_state=device.central_state, degraded=device.degraded,
        state_origin=device.state_origin, state_test=device.state_test,
        state_received_at=device.state_received_at,
        zones=[ZoneOut.model_validate(z, from_attributes=True) for z in device.zones],
        open_incident=IncidentOut.model_validate(incident, from_attributes=True)
        if incident else None,
        diag=device.last_diag if user.role == "admin" else None,  # D-022
    )


@router.get("", response_model=list[DeviceOverview])
async def list_devices(session: AsyncSession = Depends(get_session),
                       user: User = Depends(current_user)) -> list[DeviceOverview]:
    devices = (await session.scalars(select(Device).order_by(Device.id))).all()
    return [await _overview(session, d, user) for d in devices]


@router.get("/{device_id}", response_model=DeviceOverview)
async def get_device(device_id: str, session: AsyncSession = Depends(get_session),
                     user: User = Depends(current_user)) -> DeviceOverview:
    device = await session.get(Device, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="central não encontrada")
    return await _overview(session, device, user)
