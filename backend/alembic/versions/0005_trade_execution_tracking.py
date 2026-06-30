from alembic import op
import sqlalchemy as sa

revision = "0005_trade_execution_tracking"
down_revision = "0004_signal_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("trades")}
    indexes = {index["name"] for index in inspector.get_indexes("trades")}

    if "broker_order_id" not in columns:
        op.add_column("trades", sa.Column("broker_order_id", sa.String(length=32), nullable=True))
    if "entry_execution_id" not in columns:
        op.add_column("trades", sa.Column("entry_execution_id", sa.String(length=64), nullable=True))
    if "exit_execution_id" not in columns:
        op.add_column("trades", sa.Column("exit_execution_id", sa.String(length=64), nullable=True))
    if "source" not in columns:
        op.add_column("trades", sa.Column("source", sa.String(length=16), nullable=False, server_default="system"))

    if "ix_trades_broker_order_id" not in indexes:
        op.create_index("ix_trades_broker_order_id", "trades", ["broker_order_id"], unique=False)
    if "ux_trades_entry_execution_id" not in indexes:
        op.create_index("ux_trades_entry_execution_id", "trades", ["entry_execution_id"], unique=True)
    if "ux_trades_exit_execution_id" not in indexes:
        op.create_index("ux_trades_exit_execution_id", "trades", ["exit_execution_id"], unique=True)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("trades")}
    indexes = {index["name"] for index in inspector.get_indexes("trades")}

    if "ux_trades_exit_execution_id" in indexes:
        op.drop_index("ux_trades_exit_execution_id", table_name="trades")
    if "ux_trades_entry_execution_id" in indexes:
        op.drop_index("ux_trades_entry_execution_id", table_name="trades")
    if "ix_trades_broker_order_id" in indexes:
        op.drop_index("ix_trades_broker_order_id", table_name="trades")

    if "source" in columns:
        op.drop_column("trades", "source")
    if "exit_execution_id" in columns:
        op.drop_column("trades", "exit_execution_id")
    if "entry_execution_id" in columns:
        op.drop_column("trades", "entry_execution_id")
    if "broker_order_id" in columns:
        op.drop_column("trades", "broker_order_id")