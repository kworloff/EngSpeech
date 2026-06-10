"""add feature_events table for feature usage analytics

Revision ID: 016
Revises: 015
Create Date: 2026-06-10
"""
from alembic import op
import sqlalchemy as sa

revision = "016"
down_revision = "015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "feature_events",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("feature", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_feature_events_user_id", "feature_events", ["user_id"])
    op.create_index("ix_feature_events_feature", "feature_events", ["feature"])
    op.create_index("ix_feature_events_created_at", "feature_events", ["created_at"])


def downgrade() -> None:
    op.drop_table("feature_events")
