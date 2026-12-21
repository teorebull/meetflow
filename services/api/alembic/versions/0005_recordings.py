"""Add local audio recording metadata."""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0005_recordings"
down_revision: Union[str, None] = "0004_segment_fts"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "recordings",
        sa.Column("id", sa.String(length=255), nullable=False),
        sa.Column("workspace_id", sa.String(length=255), nullable=False),
        sa.Column("meeting_id", sa.String(length=255), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("media_type", sa.String(length=100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("storage_path", sa.Text(), nullable=False),
        sa.Column("consent_confirmed", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["meeting_id"], ["meetings.id"]),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_recordings_workspace_id", "recordings", ["workspace_id"])
    op.create_index("ix_recordings_meeting_id", "recordings", ["meeting_id"])


def downgrade() -> None:
    op.drop_index("ix_recordings_meeting_id", table_name="recordings")
    op.drop_index("ix_recordings_workspace_id", table_name="recordings")
    op.drop_table("recordings")
