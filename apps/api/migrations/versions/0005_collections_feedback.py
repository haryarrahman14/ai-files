"""Collections and feedback: an optional label per source and filter per room, and a reader's thumbs up or down
per answer with the Langfuse trace it belongs to.

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-25
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sources", sa.Column("collection", sa.Text))
    op.add_column("rooms", sa.Column("collection", sa.Text))
    op.add_column("messages", sa.Column("feedback", sa.Text))
    op.add_column("messages", sa.Column("trace_id", sa.Text))


def downgrade() -> None:
    op.drop_column("messages", "trace_id")
    op.drop_column("messages", "feedback")
    op.drop_column("rooms", "collection")
    op.drop_column("sources", "collection")
