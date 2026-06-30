"""add autopilot monitoring mode to settings table

Revision ID: 0007_autopilot_monitoring_mode
Revises: 0006_autopilot_settings
Create Date: 2026-03-13
"""

from alembic import op
import sqlalchemy as sa

revision = "0007_autopilot_monitoring_mode"
down_revision = "0006_autopilot_settings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = {c["name"] for c in inspector.get_columns("settings")}

    with op.batch_alter_table("settings") as batch_op:
        if "autopilot_monitoring_mode" not in existing:
            batch_op.add_column(
                sa.Column("autopilot_monitoring_mode", sa.String(32), nullable=True, server_default="active_first")
            )


def downgrade() -> None:
    with op.batch_alter_table("settings") as batch_op:
        batch_op.drop_column("autopilot_monitoring_mode")