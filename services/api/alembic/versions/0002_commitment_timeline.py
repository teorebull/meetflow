"""Create curated commitment timeline tables."""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy import inspect

from alembic import op

revision: str = "0002_commitment_timeline"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    existing_tables = inspect(op.get_bind()).get_table_names()
    required_tables = {
        "topics",
        "commitments",
        "commitment_events",
        "evidence_links",
    }
    if required_tables.issubset(existing_tables):
        return

    op.create_table(
        "topics",
        sa.Column("id", sa.String(length=255), nullable=False),
        sa.Column("workspace_id", sa.String(length=255), nullable=False),
        sa.Column("label", sa.String(length=255), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_topics_workspace_id", "topics", ["workspace_id"])
    op.create_table(
        "commitments",
        sa.Column("id", sa.String(length=255), nullable=False),
        sa.Column("workspace_id", sa.String(length=255), nullable=False),
        sa.Column("topic_id", sa.String(length=255), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("current_owner_person_id", sa.String(length=255), nullable=True),
        sa.Column("current_due_date", sa.String(length=30), nullable=True),
        sa.Column("current_status", sa.String(length=50), nullable=False),
        sa.ForeignKeyConstraint(["current_owner_person_id"], ["people.id"]),
        sa.ForeignKeyConstraint(["topic_id"], ["topics.id"]),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_commitments_workspace_id", "commitments", ["workspace_id"]
    )
    op.create_table(
        "commitment_events",
        sa.Column("id", sa.String(length=255), nullable=False),
        sa.Column("commitment_id", sa.String(length=255), nullable=False),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("meeting_id", sa.String(length=255), nullable=False),
        sa.Column("actor_id", sa.String(length=255), nullable=True),
        sa.Column("old_json", sa.Text(), nullable=False),
        sa.Column("new_json", sa.Text(), nullable=False),
        sa.Column("reason_status", sa.String(length=50), nullable=False),
        sa.Column("reason_text", sa.Text(), nullable=True),
        sa.Column("review_state", sa.String(length=50), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["people.id"]),
        sa.ForeignKeyConstraint(["commitment_id"], ["commitments.id"]),
        sa.ForeignKeyConstraint(["meeting_id"], ["meetings.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_commitment_events_commitment_id",
        "commitment_events",
        ["commitment_id"],
    )
    op.create_table(
        "evidence_links",
        sa.Column("id", sa.String(length=255), nullable=False),
        sa.Column("commitment_event_id", sa.String(length=255), nullable=False),
        sa.Column("segment_id", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=50), nullable=False),
        sa.Column("quoted_span", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["commitment_event_id"], ["commitment_events.id"]),
        sa.ForeignKeyConstraint(["segment_id"], ["segments.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_evidence_links_commitment_event_id",
        "evidence_links",
        ["commitment_event_id"],
    )
    op.create_index("ix_evidence_links_segment_id", "evidence_links", ["segment_id"])


def downgrade() -> None:
    op.drop_index("ix_evidence_links_segment_id", table_name="evidence_links")
    op.drop_index(
        "ix_evidence_links_commitment_event_id", table_name="evidence_links"
    )
    op.drop_table("evidence_links")
    op.drop_index(
        "ix_commitment_events_commitment_id", table_name="commitment_events"
    )
    op.drop_table("commitment_events")
    op.drop_index("ix_commitments_workspace_id", table_name="commitments")
    op.drop_table("commitments")
    op.drop_index("ix_topics_workspace_id", table_name="topics")
    op.drop_table("topics")
