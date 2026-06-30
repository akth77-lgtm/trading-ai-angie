"""add sharia autopilot settings

Revision ID: 0010_sharia_settings
Revises: 0009_angie_logs
Create Date: 2026-03-14
"""

from alembic import op
import sqlalchemy as sa

revision = "0010_sharia_settings"
down_revision = "0009_angie_logs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = {c["name"] for c in inspector.get_columns("settings")}

    with op.batch_alter_table("settings") as batch_op:
        if "sharia_filter_enabled" not in existing:
            batch_op.add_column(sa.Column("sharia_filter_enabled", sa.Boolean(), nullable=True, server_default=sa.true()))
        if "sharia_unknown_mode" not in existing:
            batch_op.add_column(sa.Column("sharia_unknown_mode", sa.String(length=16), nullable=True, server_default="warn"))
        if "sharia_compliant_symbols" not in existing:
            batch_op.add_column(sa.Column("sharia_compliant_symbols", sa.String(length=1024), nullable=True))
        if "sharia_non_compliant_riba_symbols" not in existing:
            batch_op.add_column(sa.Column("sharia_non_compliant_riba_symbols", sa.String(length=1024), nullable=True))
        if "sharia_non_compliant_alcohol_symbols" not in existing:
            batch_op.add_column(sa.Column("sharia_non_compliant_alcohol_symbols", sa.String(length=1024), nullable=True))
        if "sharia_non_compliant_pork_symbols" not in existing:
            batch_op.add_column(sa.Column("sharia_non_compliant_pork_symbols", sa.String(length=1024), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("settings") as batch_op:
        batch_op.drop_column("sharia_non_compliant_pork_symbols")
        batch_op.drop_column("sharia_non_compliant_alcohol_symbols")
        batch_op.drop_column("sharia_non_compliant_riba_symbols")
        batch_op.drop_column("sharia_compliant_symbols")
        batch_op.drop_column("sharia_unknown_mode")
        batch_op.drop_column("sharia_filter_enabled")