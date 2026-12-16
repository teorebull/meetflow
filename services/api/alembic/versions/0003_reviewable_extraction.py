"""Add reviewable extraction proposals and audit history."""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0003_reviewable_extraction"
down_revision: Union[str, None] = "0002_commitment_timeline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "extraction_runs",
        sa.Column("id", sa.String(length=255), nullable=False),
        sa.Column("workspace_id", sa.String(length=255), nullable=False),
        sa.Column("provider", sa.String(length=100), nullable=False),
        sa.Column("model", sa.String(length=255), nullable=True),
        sa.Column("prompt_version", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_extraction_runs_workspace_id", "extraction_runs", ["workspace_id"]
    )
    op.create_table(
        "extraction_proposals",
        sa.Column("id", sa.String(length=255), nullable=False),
        sa.Column("run_id", sa.String(length=255), nullable=False),
        sa.Column("workspace_id", sa.String(length=255), nullable=False),
        sa.Column("kind", sa.String(length=50), nullable=False),
        sa.Column("actor_alias", sa.String(length=255), nullable=True),
        sa.Column("topic_label", sa.String(length=255), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("due_date", sa.String(length=30), nullable=True),
        sa.Column("due_date_is_explicit", sa.Boolean(), nullable=False),
        sa.Column("reason_status", sa.String(length=50), nullable=False),
        sa.Column("reason_text", sa.Text(), nullable=True),
        sa.Column("proposed_update_of", sa.String(length=255), nullable=True),
        sa.Column("model_confidence", sa.Float(), nullable=True),
        sa.Column("review_state", sa.String(length=50), nullable=False),
        sa.Column("original_json", sa.Text(), nullable=False),
        sa.Column("current_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["extraction_runs.id"]),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_extraction_proposals_run_id", "extraction_proposals", ["run_id"]
    )
    op.create_index(
        "ix_extraction_proposals_workspace_id",
        "extraction_proposals",
        ["workspace_id"],
    )
    op.create_index(
        "ix_extraction_proposals_review_state",
        "extraction_proposals",
        ["review_state"],
    )
    op.create_table(
        "proposal_evidence_links",
        sa.Column("id", sa.String(length=255), nullable=False),
        sa.Column("proposal_id", sa.String(length=255), nullable=False),
        sa.Column("segment_id", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=50), nullable=False),
        sa.Column("quoted_span", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["proposal_id"], ["extraction_proposals.id"]),
        sa.ForeignKeyConstraint(["segment_id"], ["segments.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_proposal_evidence_links_proposal_id",
        "proposal_evidence_links",
        ["proposal_id"],
    )
    op.create_index(
        "ix_proposal_evidence_links_segment_id",
        "proposal_evidence_links",
        ["segment_id"],
    )
    op.create_table(
        "review_actions",
        sa.Column("id", sa.String(length=255), nullable=False),
        sa.Column("proposal_id", sa.String(length=255), nullable=False),
        sa.Column("actor", sa.String(length=255), nullable=False),
        sa.Column("action", sa.String(length=50), nullable=False),
        sa.Column("previous_state", sa.String(length=50), nullable=False),
        sa.Column("new_state", sa.String(length=50), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["proposal_id"], ["extraction_proposals.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_review_actions_proposal_id", "review_actions", ["proposal_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_review_actions_proposal_id", table_name="review_actions")
    op.drop_table("review_actions")
    op.drop_index(
        "ix_proposal_evidence_links_segment_id", table_name="proposal_evidence_links"
    )
    op.drop_index(
        "ix_proposal_evidence_links_proposal_id",
        table_name="proposal_evidence_links",
    )
    op.drop_table("proposal_evidence_links")
    op.drop_index(
        "ix_extraction_proposals_review_state", table_name="extraction_proposals"
    )
    op.drop_index(
        "ix_extraction_proposals_workspace_id", table_name="extraction_proposals"
    )
    op.drop_index(
        "ix_extraction_proposals_run_id", table_name="extraction_proposals"
    )
    op.drop_table("extraction_proposals")
    op.drop_index(
        "ix_extraction_runs_workspace_id", table_name="extraction_runs"
    )
    op.drop_table("extraction_runs")
