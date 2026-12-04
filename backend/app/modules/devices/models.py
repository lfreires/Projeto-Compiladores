from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, SmallInteger, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, utcnow


class Device(Base):
    """Último estado conhecido de uma central, como reportado por ela (nunca o desejado)."""

    __tablename__ = "devices"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    # Conectividade
    online: Mapped[bool] = mapped_column(Boolean, default=False)
    online_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    boot_id: Mapped[int | None] = mapped_column(Integer)
    fw_version: Mapped[str | None] = mapped_column(String(32))
    reset_reason: Mapped[str | None] = mapped_column(String(32))
    last_diag: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    # Retrato reportado (mensagem `state`)
    central_state: Mapped[str | None] = mapped_column(String(16))
    degraded: Mapped[bool | None] = mapped_column(Boolean)
    state_boot_id: Mapped[int | None] = mapped_column(Integer)
    state_seq: Mapped[int | None] = mapped_column(Integer)
    state_origin: Mapped[str | None] = mapped_column(String(8))
    state_test: Mapped[bool | None] = mapped_column(Boolean)
    state_device_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    state_received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    zones: Mapped[list["ZoneStatus"]] = relationship(
        back_populates="device", order_by="ZoneStatus.zone", cascade="all, delete-orphan",
        lazy="selectin",
    )


class ZoneStatus(Base):
    __tablename__ = "zone_status"

    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), primary_key=True)
    zone: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    state: Mapped[str] = mapped_column(String(16))
    al: Mapped[bool] = mapped_column(Boolean)
    deg: Mapped[bool] = mapped_column(Boolean)
    fault: Mapped[bool] = mapped_column(Boolean)
    sensor_a: Mapped[bool | None] = mapped_column(Boolean)
    sensor_b: Mapped[bool | None] = mapped_column(Boolean)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    device: Mapped[Device] = relationship(back_populates="zones")
