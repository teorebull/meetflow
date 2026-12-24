"""Deterministic lifecycle labels derived from accepted commitment history."""

from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from .commitment_state import project_commitment_state
from .models import CommitmentEventModel, CommitmentModel

LifecycleState = Literal[
    "open", "in_progress", "completed", "cancelled", "reopened", "overdue", "stale"
]


def get_commitment_lifecycle(
    session: Session,
    commitment: CommitmentModel,
    *,
    as_of: date,
    stale_after_days: int = 14,
) -> dict[str, object]:
    """Return a projection plus deterministic overdue/stale lifecycle labels."""

    projected = project_commitment_state(session, commitment.id)
    events = session.scalars(
        select(CommitmentEventModel)
        .join(CommitmentEventModel.meeting)
        .where(
            CommitmentEventModel.commitment_id == commitment.id,
            CommitmentEventModel.review_state == "accepted",
        )
        .order_by(CommitmentEventModel.sequence, CommitmentEventModel.id)
    ).all()
    last_event_at = events[-1].meeting.started_at if events else None
    terminal = projected.status in {"done", "completed"}
    cancelled = projected.status == "cancelled"
    reopened = any(
        event.event_type == "status_changed"
        and json.loads(event.old_json).get("status")
        in {"done", "completed", "cancelled"}
        and json.loads(event.new_json).get("status")
        in {"open", "in_progress"}
        for event in events
    )
    overdue = bool(
        not terminal
        and not cancelled
        and projected.due_date
        and date.fromisoformat(projected.due_date) < as_of
    )
    stale = bool(
        not terminal
        and not cancelled
        and last_event_at
        and last_event_at.date() < as_of - timedelta(days=stale_after_days)
    )
    if terminal:
        lifecycle_state: LifecycleState = "completed"
    elif cancelled:
        lifecycle_state = "cancelled"
    elif overdue:
        lifecycle_state = "overdue"
    elif reopened:
        lifecycle_state = "reopened"
    elif stale:
        lifecycle_state = "stale"
    elif projected.status == "in_progress":
        lifecycle_state = "in_progress"
    else:
        lifecycle_state = "open"
    return {
        "commitment_id": commitment.id,
        "lifecycle_state": lifecycle_state,
        "projected_status": projected.status,
        "owner_person_id": projected.owner_person_id,
        "due_date": projected.due_date,
        "as_of": as_of,
        "overdue": overdue,
        "stale": stale,
        "event_count": len(events),
        "last_event_at": last_event_at,
    }
