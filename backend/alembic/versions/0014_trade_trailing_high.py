"""add trailing_high to trades

Revision ID: 0014_trade_trailing_high
Revises: 0013_trade_learning_records
Create Date: 2026-06-29
"""

from alembic import op
import sqlalchemy as sa

revision = "0014_trade_trailing_high"
down_revision = "0013_trade_learning_records"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("trades")}

    if "trailing_high" not in columns:
        op.add_column("trades", sa.Column("trailing_high", sa.Float(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("trades")}

    if "trailing_high" in columns:
        op.drop_column("trades", "trailing_high")
