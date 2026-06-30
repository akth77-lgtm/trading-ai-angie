"""add angie logs table

Revision ID: 0009_angie_logs
Revises: 0008_angie_filters_and_sessions
Create Date: 2026-03-13
"""

from alembic import op
import sqlalchemy as sa

revision = "0009_angie_logs"
down_revision = "0008_angie_filters_and_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())
    if "angie_logs" in existing_tables:
        return

    op.create_table(
        "angie_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("level", sa.String(length=16), nullable=False, server_default="info"),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("symbol", sa.String(length=16), nullable=True),
        sa.Column("message", sa.String(length=255), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_angie_logs_level", "angie_logs", ["level"])
    op.create_index("ix_angie_logs_event_type", "angie_logs", ["event_type"])
    op.create_index("ix_angie_logs_symbol", "angie_logs", ["symbol"])
    op.create_index("ix_angie_logs_created_at", "angie_logs", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_angie_logs_created_at", table_name="angie_logs")
    op.drop_index("ix_angie_logs_symbol", table_name="angie_logs")
    op.drop_index("ix_angie_logs_event_type", table_name="angie_logs")
    op.drop_index("ix_angie_logs_level", table_name="angie_logs")
    op.drop_table("angie_logs")