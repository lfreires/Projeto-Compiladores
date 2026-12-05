"""stats: condition_changes (viradas de degradação e falha)

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-05 18:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0004'
down_revision: str | None = '0003'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('condition_changes',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('device_id', sa.String(length=32), nullable=False),
    sa.Column('zone', sa.SmallInteger(), nullable=True),
    sa.Column('condition', sa.String(length=16), nullable=False),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.Column('test', sa.Boolean(), nullable=False),
    sa.Column('at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['device_id'], ['devices.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_condition_changes_lookup', 'condition_changes',
                    ['device_id', 'condition', 'zone', 'at'], unique=False)
    # Condições já ativas antes desta versão ganham a marca inicial no último retrato que as
    # confirmou. Não há como saber desde quando valiam: o histórico anterior não foi guardado.
    op.execute("""
        INSERT INTO condition_changes (device_id, zone, condition, active, test, at)
        SELECT id, NULL, 'degraded', true, coalesce(state_test, false),
               coalesce(state_received_at, last_seen_at, now())
        FROM devices WHERE degraded
    """)
    op.execute("""
        INSERT INTO condition_changes (device_id, zone, condition, active, test, at)
        SELECT z.device_id, z.zone, 'fault', true, coalesce(d.state_test, false), z.updated_at
        FROM zone_status z JOIN devices d ON d.id = z.device_id
        WHERE z.fault
    """)


def downgrade() -> None:
    op.drop_index('ix_condition_changes_lookup', table_name='condition_changes')
    op.drop_table('condition_changes')
