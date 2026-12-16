"""Curated, replay-safe Project Alpha four-meeting historical record."""

import json
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from .commitment_state import refresh_commitment_projection
from .extraction import FixtureExtractionProvider
from .extraction_persistence import create_extraction_run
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
MEETINGS = (
    ("alpha-m1", "Sprint Planning", "2026-12-01T10:00:00+01:00"),
    ("alpha-m2", "API Readiness Check", "2026-12-03T11:00:00+01:00"),
    ("alpha-m3", "Sprint Follow-up", "2026-12-07T09:30:00+01:00"),
    ("alpha-m4", "Final QA Check", "2026-12-09T15:00:00+01:00"),
)


def _import_fixture(
    session: Session, meeting_id: str, title: str, started_at: str
) -> None:
    transcript_text = (FIXTURE_ROOT / f"{meeting_id}.txt").read_text(
        encoding="utf-8"
    )
    import_transcript(
        session,
        workspace_id="project-alpha",
        workspace_name="Project Alpha",
        meeting_id=meeting_id,
        title=title,
        started_at=datetime.fromisoformat(started_at),
        timezone="Europe/Madrid",
        transcript=parse_transcript(transcript_text, meeting_id),
    )


def _event(
    session: Session,
    *,
    event_id: str,
    commitment_id: str,
    event_type: str,
    meeting_id: str,
    actor_id: str,
    sequence: int,
    old: dict[str, object],
    new: dict[str, object],
    segment_id: str,
    quote: str,
    reason_status: str = "unknown",
    reason_text: str | None = None,
) -> None:
    """Insert a curated accepted event once, with validated original evidence."""
    existing = session.get(CommitmentEventModel, event_id)
    if existing is not None:
        if existing.commitment_id != commitment_id:
            raise ValueError(f"Existing event {event_id} belongs elsewhere")
        return

    segment = session.get(SegmentModel, segment_id)
    if segment is None or segment.transcript.meeting_id != meeting_id:
        raise ValueError(f"Missing or mismatched evidence segment {segment_id}")
    if quote not in segment.raw_text:
        raise ValueError(f"Evidence quote does not match {segment_id}")

    event = CommitmentEventModel(
        id=event_id,
        commitment_id=commitment_id,
        event_type=event_type,
        meeting_id=meeting_id,
        actor_id=actor_id,
        old_json=json.dumps(old),
        new_json=json.dumps(new),
        reason_status=reason_status,
        reason_text=reason_text,
        review_state="accepted",
        sequence=sequence,
    )
    session.add(event)
    session.add(
        EvidenceLinkModel(
            id=f"ev-{event_id.removeprefix('e-')}",
            commitment_event_id=event_id,
            segment_id=segment_id,
            role="supports",
            quoted_span=quote,
        )
    )


def seed_project_alpha(session: Session) -> None:
    """Import four synthetic meetings and append missing gold events on restart."""
    for meeting_id, title, started_at in MEETINGS:
        _import_fixture(session, meeting_id, title, started_at)
        # Persist speakers before the next meeting looks them up by ID.
        session.flush()

    for topic_id, label in (
        ("api-pagination", "API pagination"),
        ("api-authentication", "Authentication readiness"),
    ):
        if session.get(TopicModel, topic_id) is None:
            session.add(
                TopicModel(id=topic_id, workspace_id="project-alpha", label=label)
            )
    session.flush()

    anna = session.get(PersonModel, "project-alpha:person:anna")
    andreu = session.get(PersonModel, "project-alpha:person:andreu")
    if anna is None or andreu is None:
        raise ValueError("Project Alpha is missing expected fixture speakers")

    commitment = session.get(CommitmentModel, "c-api-pagination")
    if commitment is None:
        commitment = CommitmentModel(
            id="c-api-pagination",
            workspace_id="project-alpha",
            topic_id="api-pagination",
            action="Implement API pagination",
            current_owner_person_id=anna.id,
            current_due_date="2026-12-04",
            current_status="open",
        )
        session.add(commitment)
        session.flush()
    elif commitment.workspace_id != "project-alpha":
        raise ValueError("Demo commitment belongs to a different workspace")

    records = (
        dict(
            event_id="e-pagination-created",
            event_type="created",
            meeting_id="alpha-m1",
            actor_id=anna.id,
            sequence=1,
            old={},
            new={
                "action": "Implement API pagination",
                "owner_person_id": anna.id,
                "due_date": "2026-12-04",
                "status": "open",
            },
            segment_id="alpha-m1-s002",
            quote="I'll implement the API pagination by Friday, December 4.",
        ),
        dict(
            event_id="e-pagination-dependency",
            event_type="blocked",
            meeting_id="alpha-m2",
            actor_id=andreu.id,
            sequence=2,
            old={"status": "open"},
            new={
                "dependency_topic_id": "api-authentication",
                "dependency_label": "Authentication readiness",
            },
            segment_id="alpha-m2-s002",
            quote=(
                "We need authentication to be ready before pagination can be "
                "tested end to end."
            ),
            reason_text=(
                "The dependency is stated; the transcript does not yet establish "
                "it as the cause of a missed deadline."
            ),
        ),
        dict(
            event_id="e-pagination-progress",
            event_type="progress_reported",
            meeting_id="alpha-m2",
            actor_id=anna.id,
            sequence=3,
            old={},
            new={"progress": "unfinished"},
            segment_id="alpha-m2-s003",
            quote=(
                "The pagination implementation is progressing, "
                "but I haven't finished it."
            ),
        ),
        dict(
            event_id="e-pagination-due-changed",
            event_type="due_date_changed",
            meeting_id="alpha-m3",
            actor_id=anna.id,
            sequence=4,
            old={"due_date": "2026-12-04"},
            new={"due_date": "2026-12-10"},
            segment_id="alpha-m3-s002",
            quote=(
                "Because authentication is still blocked, I'll move my "
                "pagination deadline to Thursday, December 10."
            ),
            reason_status="explicit",
            reason_text=(
                "Anna explicitly cited blocked authentication as her reason "
                "for moving the deadline; it is not independently verified."
            ),
        ),
        dict(
            event_id="e-pagination-dependency-cleared",
            event_type="dependency_cleared",
            meeting_id="alpha-m4",
            actor_id=andreu.id,
            sequence=5,
            old={"dependency_status": "blocked"},
            new={"dependency_status": "reported_unblocked"},
            segment_id="alpha-m4-s001",
            quote=(
                "Authentication is deployed, so the QA team can now test "
                "pagination end to end."
            ),
            reason_text=(
                "Andreu reported authentication deployed; "
                "QA is not confirmed complete."
            ),
        ),
        dict(
            event_id="e-pagination-due-reaffirmed",
            event_type="due_date_reaffirmed",
            meeting_id="alpha-m4",
            actor_id=anna.id,
            sequence=6,
            old={"due_date": "2026-12-10"},
            new={"due_date": "2026-12-10"},
            segment_id="alpha-m4-s002",
            quote=(
                "I still plan to finish pagination on Thursday, December 10."
            ),
        ),
    )
    for record in records:
        _event(session, commitment_id=commitment.id, **record)

    refresh_commitment_projection(session, commitment)


def seed_fixture_extraction(session: Session) -> None:
    """Create the deterministic proposal set once for the demo workspace."""

    create_extraction_run(
        session,
        workspace_id="project-alpha",
        provider=FixtureExtractionProvider(),
        run_id="run-project-alpha-fixture-v1",
        provider_name="fixture",
        model=None,
        prompt_version="fixture-gold-v1",
    )
