"""add weak_topics to users

Revision ID: 001
Revises:
Create Date: 2026-05-30
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "001"
down_revision = "f2bfb1c92987"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("weak_topics", JSONB, nullable=False, server_default="[]"))


def downgrade() -> None:
    op.drop_column("users", "weak_topics")
