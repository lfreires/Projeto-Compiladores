from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, SmallInteger, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Event(Base):
    """Histórico imutável: tudo que a central reportou e as mudanças de conectividade.

    `origin = "backend"` marca eventos sintetizados pelo próprio backend (online/offline).
    """

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    event_uid: Mapped[str] = mapped_column(String(80), unique=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), index=True)
    boot_id: Mapped[int | None] = mapped_column(Integer)
    seq: Mapped[int | None] = mapped_column(Integer)

    type: Mapped[str] = mapped_column(String(32))
    zone: Mapped[int | None] = mapped_column(SmallInteger)
    zone_state: Mapped[str | None] = mapped_column(String(16))
    central_state: Mapped[str | None] = mapped_column(String(16))
    degraded: Mapped[bool | None] = mapped_column(Boolean)
    fault_code: Mapped[str | None] = mapped_column(String(32))
    reason: Mapped[str | None] = mapped_column(String(64))

    origin: Mapped[str] = mapped_column(String(8))
    test: Mapped[bool] = mapped_column(Boolean)
    device_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    incident_id: Mapped[int | None] = mapped_column(ForeignKey("incidents.id"), index=True)
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    @property
    def fault_active(self) -> bool | None:
        """Só em eventos `fault`: se a falha começou (true) ou terminou (false)."""
        if self.type != "fault" or not self.payload:
            return None
        value = self.payload.get("fault_active")
        return value if isinstance(value, bool) else None
