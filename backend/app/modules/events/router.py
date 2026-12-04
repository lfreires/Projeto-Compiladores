from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.modules.events.models import Event

router = APIRouter(prefix="/api/events", tags=["events"])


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
    reason: str | None
    origin: str
    test: bool
    device_ts: datetime | None
    received_at: datetime
    incident_id: int | None


@router.get("", response_model=list[EventOut])
async def list_events(
    device_id: str | None = None,
    include_test: bool = True,
    limit: int = Query(50, ge=1, le=500),
    session: AsyncSession = Depends(get_session),
) -> list[Event]:
    query = select(Event).order_by(Event.received_at.desc(), Event.id.desc()).limit(limit)
    if device_id:
        query = query.where(Event.device_id == device_id)
    if not include_test:
        query = query.where(Event.test.is_(False))
    return list((await session.scalars(query)).all())
