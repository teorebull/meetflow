"""Allow auditable manual speaker assignments."""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0009_speaker_corrections"
down_revision: Union[str, None] = "0008_project_actions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {
        column["name"] for column in inspector.get_columns("transcript_corrections")
    }
    if "corrected_speaker_person_id" not in columns:
        op.add_column(
            "transcript_corrections",
            sa.Column(
                "corrected_speaker_person_id", sa.String(length=255), nullable=True
            ),
        )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {
        column["name"] for column in inspector.get_columns("transcript_corrections")
    }
    if "corrected_speaker_person_id" in columns:
        op.drop_column("transcript_corrections", "corrected_speaker_person_id")
