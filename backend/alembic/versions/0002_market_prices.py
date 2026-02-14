from alembic import op
import sqlalchemy as sa

revision = "0002_market_prices"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "market_prices",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("price", sa.Float(), nullable=False),
        sa.Column("timestamp", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_market_prices_symbol", "market_prices", ["symbol"])
    op.create_index("ix_market_prices_timestamp", "market_prices", ["timestamp"])


def downgrade() -> None:
    op.drop_index("ix_market_prices_timestamp", table_name="market_prices")
    op.drop_index("ix_market_prices_symbol", table_name="market_prices")
    op.drop_table("market_prices")
