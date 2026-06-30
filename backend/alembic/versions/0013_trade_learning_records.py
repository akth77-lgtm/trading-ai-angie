"""add trade learning records table

Revision ID: 0013_trade_learning_records
Revises: 0012_sharia_profile_metadata
Create Date: 2026-03-16
"""

from alembic import op
import sqlalchemy as sa

revision = "0013_trade_learning_records"
down_revision = "0012_sharia_profile_metadata"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "trade_learning_records" in existing_tables:
        return

    op.create_table(
        "trade_learning_records",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("trade_id", sa.Integer(), nullable=False),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False, server_default="system"),
        sa.Column("horizon", sa.String(length=32), nullable=True),
        sa.Column("entry_reason", sa.String(length=64), nullable=True),
        sa.Column("exit_reason", sa.String(length=64), nullable=True),
        sa.Column("entry_confidence", sa.Float(), nullable=True),
        sa.Column("exit_confidence", sa.Float(), nullable=True),
        sa.Column("entry_change_pct", sa.Float(), nullable=True),
        sa.Column("exit_change_pct", sa.Float(), nullable=True),
        sa.Column("entry_price", sa.Float(), nullable=True),
        sa.Column("exit_price", sa.Float(), nullable=True),
        sa.Column("qty", sa.Float(), nullable=True),
        sa.Column("pnl", sa.Float(), nullable=True),
        sa.Column("pnl_pct", sa.Float(), nullable=True),
        sa.Column("hold_minutes", sa.Float(), nullable=True),
        sa.Column("open_positions_at_entry", sa.Integer(), nullable=True),
        sa.Column("open_positions_at_exit", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_trade_learning_records_trade_id", "trade_learning_records", ["trade_id"], unique=True)
    op.create_index("ix_trade_learning_records_symbol", "trade_learning_records", ["symbol"], unique=False)
    op.create_index("ix_trade_learning_records_created_at", "trade_learning_records", ["created_at"], unique=False)
    op.create_index("ix_trade_learning_records_updated_at", "trade_learning_records", ["updated_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_trade_learning_records_updated_at", table_name="trade_learning_records")
    op.drop_index("ix_trade_learning_records_created_at", table_name="trade_learning_records")
    op.drop_index("ix_trade_learning_records_symbol", table_name="trade_learning_records")
    op.drop_index("ix_trade_learning_records_trade_id", table_name="trade_learning_records")
    op.drop_table("trade_learning_records")