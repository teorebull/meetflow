"""Deterministic current-state projection from accepted, append-only events."""

import json
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import CommitmentEventModel, CommitmentModel


@dataclass(frozen=True)
class ProjectedCommitment:
    owner_person_id: str | None
    due_date: str | None
    status: str


def project_commitment_state(
    session: Session, commitment_id: str
) -> ProjectedCommitment:
    """Replay accepted events; never derive commitment state from the cached columns.

    Progress and dependency reports are evidence-backed observations, not silent
    modifications of an agreed deadline or formal completion status.
    """
    events = session.scalars(
        select(CommitmentEventModel)
        .where(
            CommitmentEventModel.commitment_id == commitment_id,
            CommitmentEventModel.review_state == "accepted",
        )
        .order_by(CommitmentEventModel.sequence, CommitmentEventModel.id)
    ).all()
    if not events or events[0].event_type != "created":
        raise ValueError("An accepted created event is required for projection")

    owner: str | None = None
    due_date: str | None = None
    status = "unknown"
    last_sequence = 0
    for event in events:
        if event.sequence <= last_sequence:
            raise ValueError("Commitment events must have unique ordered sequences")
        last_sequence = event.sequence
        previous = json.loads(event.old_json)
        current = json.loads(event.new_json)
        if event.event_type == "created":
            if event is not events[0]:
                raise ValueError("Duplicate commitment creation")
            owner = current.get("owner_person_id", event.actor_id)
            due_date = current.get("due_date")
            status = current.get("status", "open")
        elif event.event_type == "due_date_changed":
            if previous.get("due_date") != due_date:
                raise ValueError("Stale previous due date in commitment event")
            updated = current.get("due_date")
            if not updated or updated == due_date:
                raise ValueError("Deadline change must specify a new date")
            due_date = updated
        elif event.event_type == "owner_changed":
            if previous.get("owner_person_id") != owner:
                raise ValueError("Stale previous owner in commitment event")
            owner = current.get("owner_person_id")
        elif event.event_type == "status_changed":
            if previous.get("status") != status:
                raise ValueError("Stale previous status in commitment event")
            status = current["status"]
        elif event.event_type == "due_date_reaffirmed":
            if (
                previous.get("due_date") != due_date
                or current.get("due_date") != due_date
            ):
                raise ValueError("Reaffirmation cannot silently revise a deadline")
        # Dependency and progress reports do not overwrite accepted state.
    return ProjectedCommitment(
        owner_person_id=owner, due_date=due_date, status=status
    )


def refresh_commitment_projection(
    session: Session, commitment: CommitmentModel
) -> ProjectedCommitment:
    """Cache a replayable state without altering any historical event."""
    session.flush()
    state = project_commitment_state(session, commitment.id)
    commitment.current_owner_person_id = state.owner_person_id
    commitment.current_due_date = state.due_date
    commitment.current_status = state.status
    return state
