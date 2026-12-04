from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.modules.incidents.models import Incident

router = APIRouter(prefix="/api/incidents", tags=["incidents"])


class IncidentOut(BaseModel):
    id: int
    device_id: str
    status: str
    zones: list[int]
    confirmed: bool
    degraded: bool
    test: bool
    opened_at: datetime
    last_event_at: datetime
    closed_at: datetime | None


@router.get("", response_model=list[IncidentOut])
async def list_incidents(
    device_id: str | None = None,
    include_test: bool = True,
    limit: int = Query(20, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
) -> list[Incident]:
    query = select(Incident).order_by(Incident.opened_at.desc()).limit(limit)
    if device_id:
        query = query.where(Incident.device_id == device_id)
    if not include_test:
        query = query.where(Incident.test.is_(False))
    return list((await session.scalars(query)).all())
