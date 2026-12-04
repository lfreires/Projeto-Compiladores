from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

# Estados em que o comando ainda espera resposta. A regra "um pendente por central" é garantida
# pelo próprio banco (índice único parcial), não só pelo código.
PENDING_STATUSES = ("PENDING", "FORWARDED")


class Command(Base):
    """Pedido de arme/desarme e seu ciclo de vida (FT-002). É também o histórico de comandos."""

    __tablename__ = "commands"
    __table_args__ = (
        Index("uq_command_one_pending_per_device", "device_id", unique=True,
              postgresql_where=text("status IN ('PENDING', 'FORWARDED')")),
    )

    cmd_id: Mapped[UUID] = mapped_column(PgUUID(as_uuid=True), primary_key=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), index=True)
    type: Mapped[str] = mapped_column(String(8))  # ARM | DISARM
    status: Mapped[str] = mapped_column(String(12))
    reason: Mapped[str | None] = mapped_column(String(64))
    requested_by: Mapped[str] = mapped_column(String(64))
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    forwarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    central_state: Mapped[str | None] = mapped_column(String(16))
