"""add daily checkin fields

Revision ID: 008
Revises: 007
Create Date: 2026-06-03
"""
from alembic import op
import sqlalchemy as sa

revision = "008"
down_revision = "007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("checkin_topic", sa.String(256), nullable=True))
    op.add_column("users", sa.Column("checkin_streak", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("users", sa.Column("checkin_last_date", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "checkin_last_date")
    op.drop_column("users", "checkin_streak")
    op.drop_column("users", "checkin_topic")
