"""add duels table

Revision ID: 012
Revises: 011
Create Date: 2026-06-06
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "012"
down_revision = "011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "duels",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("challenger_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("opponent_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("level", sa.String(8), nullable=False),
        sa.Column("questions", JSONB, nullable=False, server_default="[]"),
        sa.Column("challenger_answers", JSONB, nullable=False, server_default="[]"),
        sa.Column("opponent_answers", JSONB, nullable=False, server_default="[]"),
        sa.Column("challenger_score", sa.Integer, nullable=False, server_default="0"),
        sa.Column("opponent_score", sa.Integer, nullable=False, server_default="0"),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_duels_challenger_id", "duels", ["challenger_id"])
    op.create_index("ix_duels_opponent_id", "duels", ["opponent_id"])
    op.create_index("ix_duels_status", "duels", ["status"])


def downgrade() -> None:
    op.drop_index("ix_duels_status", "duels")
    op.drop_index("ix_duels_opponent_id", "duels")
    op.drop_index("ix_duels_challenger_id", "duels")
    op.drop_table("duels")
