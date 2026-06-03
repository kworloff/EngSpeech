"""add pronunciation_sessions table

Revision ID: 005
Revises: 004
Create Date: 2026-06-03
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "005"
down_revision = "004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pronunciation_sessions",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("accuracy", sa.Float, nullable=False),
        sa.Column("fluency", sa.Float, nullable=False),
        sa.Column("overall", sa.Float, nullable=False),
        sa.Column("wpm", sa.Float, nullable=False),
        sa.Column("word_count", sa.Integer, nullable=False),
        sa.Column("duration", sa.Float, nullable=False),
        sa.Column("problem_words", JSONB, nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_pronunciation_sessions_user_id", "pronunciation_sessions", ["user_id"])


def downgrade() -> None:
    op.drop_table("pronunciation_sessions")
