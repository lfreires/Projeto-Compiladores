from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

CONDITION_DEGRADED = "degraded"  # central em modo degradado (`degraded` do retrato)
CONDITION_FAULT = "fault"  # zona com falha (`zones[].fault` do retrato)


class ConditionChange(Base):
    """Mudança de degradação ou falha vista num retrato `state`.

    O firmware não gera evento quando só essas flags mudam (ver report_diff.h), então o backend
    anota cada virada aqui. É a base do tempo degradado e do tempo em falha (FT-005).
    """

    __tablename__ = "condition_changes"
    __table_args__ = (Index("ix_condition_changes_lookup", "device_id", "condition", "zone", "at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"))
    zone: Mapped[int | None] = mapped_column(SmallInteger)  # null = central
    condition: Mapped[str] = mapped_column(String(16))
    active: Mapped[bool] = mapped_column(Boolean)
    test: Mapped[bool] = mapped_column(Boolean)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
