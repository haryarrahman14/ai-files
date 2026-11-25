"""quarantined_chunks keeps what the upload guard held back, for review; search never reads it.

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-25
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "quarantined_chunks",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("source_id", UUID(as_uuid=True), sa.ForeignKey("sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("page", sa.Integer),
        sa.Column("text", sa.Text, nullable=False),
    )
    op.create_index("ix_quarantined_chunks_source_id", "quarantined_chunks", ["source_id"])


def downgrade() -> None:
    op.drop_table("quarantined_chunks")
