from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session, utcnow
from app.modules.stats import service
from app.modules.stats.schemas import StatsOut

router = APIRouter(prefix="/api", tags=["stats"])

DEFAULT_PERIOD = timedelta(days=7)
MAX_PERIOD = timedelta(days=366)


def resolve_period(start: datetime | None, end: datetime | None,
                   now: datetime) -> tuple[datetime, datetime]:
    """Período pedido, com padrão dos últimos 7 dias; 422 se invertido ou longo demais."""
    end = end or now
    start = start or end - DEFAULT_PERIOD
    if start.tzinfo is None or end.tzinfo is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "start e end precisam de fuso horário")
    if start >= end:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "start precisa ser antes de end")
    if end - start > MAX_PERIOD:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "período maior que 366 dias")
    return start, end


@router.get("/stats", response_model=StatsOut,
            responses={404: {"description": "Central inexistente"},
                       422: {"description": "Período inválido"}})
async def get_stats(
    device_id: str,
    zone: int | None = Query(None, ge=1, le=4),
    start: datetime | None = None,
    end: datetime | None = None,
    include_test: bool = False,
    session: AsyncSession = Depends(get_session),
) -> StatsOut:
    """calcular_estatisticas (RF-31): disparos, degradação, falha e offline no período."""
    start, end = resolve_period(start, end, utcnow())
    try:
        return await service.calcular_estatisticas(
            session, device_id=device_id, zone=zone, start=start, end=end,
            include_test=include_test, now=utcnow())
    except service.DeviceNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "central não encontrada") from None
