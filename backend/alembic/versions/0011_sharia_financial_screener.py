"""add sharia financial screener

Revision ID: 0011_sharia_financial_screener
Revises: 0010_sharia_settings
Create Date: 2026-03-14
"""

from alembic import op
import sqlalchemy as sa

revision = "0011_sharia_financial_screener"
down_revision = "0010_sharia_settings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_settings = {c["name"] for c in inspector.get_columns("settings")}

    with op.batch_alter_table("settings") as batch_op:
        if "sharia_use_financial_screener" not in existing_settings:
            batch_op.add_column(sa.Column("sharia_use_financial_screener", sa.Boolean(), nullable=True, server_default=sa.true()))
        if "sharia_debt_equity_max" not in existing_settings:
            batch_op.add_column(sa.Column("sharia_debt_equity_max", sa.Float(), nullable=True, server_default="0.33"))
        if "sharia_interest_sales_max" not in existing_settings:
            batch_op.add_column(sa.Column("sharia_interest_sales_max", sa.Float(), nullable=True, server_default="0.05"))
        if "sharia_receivables_market_cap_max" not in existing_settings:
            batch_op.add_column(sa.Column("sharia_receivables_market_cap_max", sa.Float(), nullable=True, server_default="0.33"))

    existing_tables = set(inspector.get_table_names())
    if "sharia_screening_profiles" not in existing_tables:
        op.create_table(
            "sharia_screening_profiles",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("symbol", sa.String(length=16), nullable=False),
            sa.Column("debt_equity", sa.Float(), nullable=True),
            sa.Column("interest_sales", sa.Float(), nullable=True),
            sa.Column("receivables_market_cap", sa.Float(), nullable=True),
            sa.Column("source", sa.String(length=64), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        )
        op.create_index("ix_sharia_screening_profiles_symbol", "sharia_screening_profiles", ["symbol"], unique=True)
        op.create_index("ix_sharia_screening_profiles_updated_at", "sharia_screening_profiles", ["updated_at"])


def downgrade() -> None:
    op.drop_index("ix_sharia_screening_profiles_updated_at", table_name="sharia_screening_profiles")
    op.drop_index("ix_sharia_screening_profiles_symbol", table_name="sharia_screening_profiles")
    op.drop_table("sharia_screening_profiles")

    with op.batch_alter_table("settings") as batch_op:
        batch_op.drop_column("sharia_receivables_market_cap_max")
        batch_op.drop_column("sharia_interest_sales_max")
        batch_op.drop_column("sharia_debt_equity_max")
        batch_op.drop_column("sharia_use_financial_screener")
