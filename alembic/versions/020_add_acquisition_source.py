"""add acquisition_source to users

Revision ID: 020
Revises: 019
Create Date: 2026-08-04
"""
from alembic import op
import sqlalchemy as sa

revision = '020'
down_revision = '019'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS acquisition_source VARCHAR(64)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_users_acquisition_source ON users (acquisition_source)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_users_acquisition_source")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS acquisition_source")
