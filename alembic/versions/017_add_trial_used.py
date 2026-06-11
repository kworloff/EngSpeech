"""add trial_used column to users

Revision ID: 017
Revises: 016
Create Date: 2026-06-11
"""
from alembic import op
import sqlalchemy as sa

revision = "017"
down_revision = "016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("trial_used", sa.Boolean, nullable=False, server_default="false"))


def downgrade() -> None:
    op.drop_column("users", "trial_used")
