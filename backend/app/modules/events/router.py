from datetime import datetime
from enum import StrEnum

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.modules.events.models import Event
from app.modules.stats.service import consultar_eventos

router = APIRouter(prefix="/api/events", tags=["events"])


class EventType(StrEnum):
    ZONE_STATE_CHANGED = "zone_state_changed"
    CENTRAL_STATE_CHANGED = "central_state_changed"
    FAULT = "fault"
    DEVICE_ONLINE = "device_online"
    DEVICE_OFFLINE = "device_offline"


class EventOut(BaseModel):
    id: int
    event_uid: str
    device_id: str
    type: str
    zone: int | None
    zone_state: str | None
    central_state: str | None
    degraded: bool | None
    fault_code: str | None
    fault_active: bool | None = None  # só em `fault` (v0.5)
    reason: str | None
    origin: str
    test: bool
    device_ts: datetime | None
    received_at: datetime
    incident_id: int | None


@router.get("", response_model=list[EventOut])
async def list_events(
    device_id: str | None = None,
    zone: int | None = Query(None, ge=1, le=4),
    type: EventType | None = None,  # noqa: A002 - nome do filtro na API
    start: datetime | None = Query(None, description="received_at >= start"),
    end: datetime | None = Query(None, description="received_at < end"),
    include_test: bool = True,
    limit: int = Query(50, ge=1, le=500),
    session: AsyncSession = Depends(get_session),
) -> list[Event]:
    """consultar_eventos (RF-31): histórico filtrável, mais recente primeiro."""
    return await consultar_eventos(session, device_id=device_id, zone=zone,
                                   type_=type.value if type else None, start=start, end=end,
                                   include_test=include_test, limit=limit)
