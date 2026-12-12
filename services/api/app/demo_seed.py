"""Curated, deterministic Project Alpha timeline seed data."""

import json
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from .ingestion import parse_transcript
from .models import (
    CommitmentEventModel,
    CommitmentModel,
    EvidenceLinkModel,
    PersonModel,
    SegmentModel,
    TopicModel,
)
from .persistence import import_transcript

PROJECT_ROOT = Path(__file__).resolve().parents[3]
FIXTURE_ROOT = PROJECT_ROOT / "data" / "fixtures" / "project_alpha"


def _import_fixture(
    session: Session,
    *,
    meeting_id: str,
    title: str,
    started_at: str,
) -> None:
    transcript_text = (FIXTURE_ROOT / f"{meeting_id}.txt").read_text(encoding="utf-8")
    parsed = parse_transcript(transcript_text, meeting_id)
    import_transcript(
        session,
        workspace_id="project-alpha",
        workspace_name="Project Alpha",
        meeting_id=meeting_id,
        title=title,
        started_at=datetime.fromisoformat(started_at),
        timezone="Europe/Madrid",
        transcript=parsed,
    )
    session.flush()


def seed_project_alpha(session: Session) -> None:
    """Import M1/M2 and create the accepted first timeline exactly once."""

    _import_fixture(
        session,
        meeting_id="alpha-m1",
        title="Sprint Planning",
        started_at="2026-12-01T10:00:00+01:00",
    )
    _import_fixture(
        session,
        meeting_id="alpha-m2",
        title="API Readiness Check",
        started_at="2026-12-03T11:00:00+01:00",
    )
    session.flush()

    commitment = session.get(CommitmentModel, "c-api-pagination")
    if commitment is not None:
        return

    pagination_topic = TopicModel(
        id="api-pagination", workspace_id="project-alpha", label="API pagination"
    )
    authentication_topic = TopicModel(
        id="api-authentication",
        workspace_id="project-alpha",
        label="Authentication readiness",
    )
    session.add_all([pagination_topic, authentication_topic])

    anna = session.get(PersonModel, "project-alpha:person:anna")
    andreu = session.get(PersonModel, "project-alpha:person:andreu")
    if anna is None or andreu is None:
        raise ValueError("Project Alpha seed is missing expected fixture speakers")

    commitment = CommitmentModel(
        id="c-api-pagination",
        workspace_id="project-alpha",
        topic_id=pagination_topic.id,
        action="Implement API pagination",
        current_owner_person_id=anna.id,
        current_due_date="2026-12-04",
        current_status="open",
    )
    created_event = CommitmentEventModel(
        id="e-pagination-created",
        commitment_id=commitment.id,
        event_type="created",
        meeting_id="alpha-m1",
        actor_id=anna.id,
        old_json=json.dumps({}),
        new_json=json.dumps(
            {"action": commitment.action, "due_date": commitment.current_due_date}
        ),
        reason_status="unknown",
        reason_text=None,
        review_state="accepted",
        sequence=1,
    )
    dependency_event = CommitmentEventModel(
        id="e-pagination-dependency",
        commitment_id=commitment.id,
        event_type="blocked",
        meeting_id="alpha-m2",
        actor_id=andreu.id,
        old_json=json.dumps({"status": "open"}),
        new_json=json.dumps(
            {
                "dependency_topic_id": authentication_topic.id,
                "dependency_label": authentication_topic.label,
            }
        ),
        reason_status="unknown",
        reason_text=(
            "The dependency is stated; the transcript does not yet establish it "
            "as the cause of a missed deadline."
        ),
        review_state="accepted",
        sequence=2,
    )
    session.add_all([commitment, created_event, dependency_event])

    evidence = [
        EvidenceLinkModel(
            id="ev-pagination-created",
            commitment_event_id=created_event.id,
            segment_id="alpha-m1-s002",
            role="supports",
            quoted_span="I'll implement the API pagination by Friday, December 4.",
        ),
        EvidenceLinkModel(
            id="ev-pagination-dependency",
            commitment_event_id=dependency_event.id,
            segment_id="alpha-m2-s002",
            role="supports",
            quoted_span=(
                "We need authentication to be ready before pagination can be "
                "tested end to end."
            ),
        ),
    ]
    for link in evidence:
        if session.get(SegmentModel, link.segment_id) is None:
            raise ValueError(f"Missing evidence segment {link.segment_id}")
    session.add_all(evidence)
