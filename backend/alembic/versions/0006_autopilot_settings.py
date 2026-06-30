"""add autopilot settings to settings table

Revision ID: 0006_autopilot_settings
Revises: 0005_trade_execution_tracking
Create Date: 2026-03-13
"""

from alembic import op
import sqlalchemy as sa

revision = "0006_autopilot_settings"
down_revision = "0005_trade_execution_tracking"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = {c["name"] for c in inspector.get_columns("settings")}

    with op.batch_alter_table("settings") as batch_op:
        if "autopilot_symbols" not in existing:
            batch_op.add_column(
                sa.Column("autopilot_symbols", sa.String(512), nullable=True)
            )
        if "autopilot_interval_seconds" not in existing:
            batch_op.add_column(
                sa.Column("autopilot_interval_seconds", sa.Integer(), nullable=True, server_default="30")
            )
        if "autopilot_horizon" not in existing:
            batch_op.add_column(
                sa.Column("autopilot_horizon", sa.String(32), nullable=True, server_default="intraday")
            )
        if "autopilot_lookback_points" not in existing:
            batch_op.add_column(
                sa.Column("autopilot_lookback_points", sa.Integer(), nullable=True, server_default="2")
            )


def downgrade() -> None:
    with op.batch_alter_table("settings") as batch_op:
        batch_op.drop_column("autopilot_lookback_points")
        batch_op.drop_column("autopilot_horizon")
        batch_op.drop_column("autopilot_interval_seconds")
        batch_op.drop_column("autopilot_symbols")
