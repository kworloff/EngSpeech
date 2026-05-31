"""add activity_log to users

Revision ID: 003
Revises: 002
Create Date: 2026-05-31
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "003"
down_revision = "002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("activity_log", JSONB, nullable=False, server_default="{}"))


def downgrade() -> None:
    op.drop_column("users", "activity_log")
