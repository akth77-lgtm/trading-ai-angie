"""add sharia profile metadata columns

Revision ID: 0012_sharia_profile_metadata
Revises: 0011_sharia_financial_screener
Create Date: 2026-03-14
"""

from alembic import op
import sqlalchemy as sa

revision = "0012_sharia_profile_metadata"
down_revision = "0011_sharia_financial_screener"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = {c["name"] for c in inspector.get_columns("sharia_screening_profiles")}

    with op.batch_alter_table("sharia_screening_profiles") as batch_op:
        if "company_name" not in existing:
            batch_op.add_column(sa.Column("company_name", sa.String(length=128), nullable=True))
        if "sector" not in existing:
            batch_op.add_column(sa.Column("sector", sa.String(length=128), nullable=True))
        if "compliance_status" not in existing:
            batch_op.add_column(sa.Column("compliance_status", sa.String(length=32), nullable=True, server_default="compliant"))
        if "source_url" not in existing:
            batch_op.add_column(sa.Column("source_url", sa.String(length=255), nullable=True))
        if "last_synced_at" not in existing:
            batch_op.add_column(sa.Column("last_synced_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("sharia_screening_profiles") as batch_op:
        batch_op.drop_column("last_synced_at")
        batch_op.drop_column("source_url")
        batch_op.drop_column("compliance_status")
        batch_op.drop_column("sector")
        batch_op.drop_column("company_name")
