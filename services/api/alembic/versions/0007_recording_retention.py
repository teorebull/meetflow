"""Add explicit recording retention metadata."""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0007_recording_retention"
down_revision: Union[str, None] = "0006_transcript_corrections"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("recordings", sa.Column("retention_until", sa.DateTime()))


def downgrade() -> None:
    op.drop_column("recordings", "retention_until")
