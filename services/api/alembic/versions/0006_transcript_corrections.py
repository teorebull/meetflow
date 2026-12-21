"""Add timestamp ends and append-only transcript corrections."""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0006_transcript_corrections"
down_revision: Union[str, None] = "0005_recordings"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "segments", sa.Column("end_timestamp_ms", sa.Integer(), nullable=True)
    )
    op.create_table(
        "transcript_corrections",
        sa.Column("id", sa.String(length=255), nullable=False),
        sa.Column("recording_id", sa.String(length=255), nullable=False),
        sa.Column("segment_id", sa.String(length=255), nullable=False),
        sa.Column("original_text", sa.Text(), nullable=False),
        sa.Column("corrected_text", sa.Text(), nullable=False),
        sa.Column("editor", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["recording_id"], ["recordings.id"]),
        sa.ForeignKeyConstraint(["segment_id"], ["segments.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_transcript_corrections_recording_id",
        "transcript_corrections",
        ["recording_id"],
    )
    op.create_index(
        "ix_transcript_corrections_segment_id",
        "transcript_corrections",
        ["segment_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_transcript_corrections_segment_id",
        table_name="transcript_corrections",
    )
    op.drop_index(
        "ix_transcript_corrections_recording_id",
        table_name="transcript_corrections",
    )
    op.drop_table("transcript_corrections")
    op.drop_column("segments", "end_timestamp_ms")
