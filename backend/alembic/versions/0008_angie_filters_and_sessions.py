"""add configurable angie filters and session controls

Revision ID: 0008_angie_filters_and_sessions
Revises: 0007_autopilot_monitoring_mode
Create Date: 2026-03-13
"""

from alembic import op
import sqlalchemy as sa

revision = "0008_angie_filters_and_sessions"
down_revision = "0007_autopilot_monitoring_mode"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = {c["name"] for c in inspector.get_columns("settings")}

    with op.batch_alter_table("settings") as batch_op:
        if "filter_require_above_sma50" not in existing:
            batch_op.add_column(sa.Column("filter_require_above_sma50", sa.Boolean(), nullable=True, server_default=sa.true()))
        if "filter_max_drop_pct" not in existing:
            batch_op.add_column(sa.Column("filter_max_drop_pct", sa.Float(), nullable=True, server_default="0.05"))
        if "filter_min_volume" not in existing:
            batch_op.add_column(sa.Column("filter_min_volume", sa.Float(), nullable=True, server_default="25000"))
        if "filter_max_spread_pct" not in existing:
            batch_op.add_column(sa.Column("filter_max_spread_pct", sa.Float(), nullable=True, server_default="0.015"))
        if "risk_time_stop_minutes" not in existing:
            batch_op.add_column(sa.Column("risk_time_stop_minutes", sa.Integer(), nullable=True, server_default="240"))
        if "trading_allow_after_hours" not in existing:
            batch_op.add_column(sa.Column("trading_allow_after_hours", sa.Boolean(), nullable=True, server_default=sa.false()))
        if "trading_after_hours_allowlist" not in existing:
            batch_op.add_column(sa.Column("trading_after_hours_allowlist", sa.String(512), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("settings") as batch_op:
        batch_op.drop_column("trading_after_hours_allowlist")
        batch_op.drop_column("trading_allow_after_hours")
        batch_op.drop_column("risk_time_stop_minutes")
        batch_op.drop_column("filter_max_spread_pct")
        batch_op.drop_column("filter_min_volume")
        batch_op.drop_column("filter_max_drop_pct")
        batch_op.drop_column("filter_require_above_sma50")
