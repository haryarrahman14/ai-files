"""chunks.tsv indexes both the exact ('simple') and the stemmed ('indonesian') forms of every word.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-24
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import TSVECTOR

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def _tsv(expression: str) -> None:
    """A generated column's expression cannot be altered: drop it (its index goes with it) and add it again."""
    op.drop_column("chunks", "tsv")
    op.add_column("chunks", sa.Column("tsv", TSVECTOR, sa.Computed(expression, persisted=True), nullable=False))
    op.create_index("chunks_tsv_idx", "chunks", ["tsv"], postgresql_using="gin")


def upgrade() -> None:
    _tsv("to_tsvector('simple', text) || to_tsvector('indonesian', text)")


def downgrade() -> None:
    _tsv("to_tsvector('simple', text)")
