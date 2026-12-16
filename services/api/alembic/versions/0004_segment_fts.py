"""Add the local SQLite full-text segment index."""

from typing import Sequence, Union

from alembic import op

revision: str = "0004_segment_fts"
down_revision: Union[str, None] = "0003_reviewable_extraction"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if op.get_bind().dialect.name == "sqlite":
        op.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS segment_search "
            "USING fts5(segment_id UNINDEXED, raw_text)"
        )


def downgrade() -> None:
    if op.get_bind().dialect.name == "sqlite":
        op.execute("DROP TABLE IF EXISTS segment_search")
