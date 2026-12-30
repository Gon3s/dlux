"""add watched_downloads

Revision ID: 7a1f0c2d9b34
Revises: c9e223dc32da
Create Date: 2026-12-30 00:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "7a1f0c2d9b34"
down_revision: str | None = "c9e223dc32da"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # The app's startup create_all may already have created the table.
    if sa.inspect(op.get_bind()).has_table("watched_downloads"):
        return
    op.create_table(
        "watched_downloads",
        sa.Column("download_id", sa.String(length=36), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("download_id"),
    )


def downgrade() -> None:
    op.drop_table("watched_downloads")
