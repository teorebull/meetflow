"""Add reviewed internal project actions and append-only action events."""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0008_project_actions"
down_revision: Union[str, None] = "0007_recording_retention"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "project_actions",
        sa.Column("id", sa.String(length=255), nullable=False),
        sa.Column("workspace_id", sa.String(length=255), nullable=False),
        sa.Column("source_proposal_id", sa.String(length=255), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("topic_label", sa.String(length=255), nullable=False),
        sa.Column("owner_person_id", sa.String(length=255), nullable=True),
        sa.Column("due_date", sa.String(length=30), nullable=True),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["owner_person_id"], ["people.id"]),
        sa.ForeignKeyConstraint(
            ["source_proposal_id"], ["extraction_proposals.id"]
        ),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_proposal_id"),
    )
    op.create_index(
        "ix_project_actions_workspace_id", "project_actions", ["workspace_id"]
    )
    op.create_index(
        "ix_project_actions_source_proposal_id",
        "project_actions",
        ["source_proposal_id"],
        unique=True,
    )
    op.create_table(
        "project_action_events",
        sa.Column("id", sa.String(length=255), nullable=False),
        sa.Column("action_id", sa.String(length=255), nullable=False),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("actor", sa.String(length=255), nullable=False),
        sa.Column("old_json", sa.Text(), nullable=False),
        sa.Column("new_json", sa.Text(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["action_id"], ["project_actions.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_project_action_events_action_id",
        "project_action_events",
        ["action_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_project_action_events_action_id", table_name="project_action_events"
    )
    op.drop_table("project_action_events")
    op.drop_index(
        "ix_project_actions_source_proposal_id", table_name="project_actions"
    )
    op.drop_index("ix_project_actions_workspace_id", table_name="project_actions")
    op.drop_table("project_actions")
