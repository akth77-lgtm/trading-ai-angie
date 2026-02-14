from alembic import op
import sqlalchemy as sa

revision = "0003_settings_position_sizing"
down_revision = "0002_market_prices"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "settings",
        sa.Column("base_order_qty", sa.Float(), nullable=False, server_default="1.0"),
    )
    op.add_column(
        "settings",
        sa.Column("max_position_qty", sa.Float(), nullable=False, server_default="10.0"),
    )


def downgrade() -> None:
    op.drop_column("settings", "max_position_qty")
    op.drop_column("settings", "base_order_qty")
