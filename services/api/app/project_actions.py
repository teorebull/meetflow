"""Deterministic review and lifecycle rules for internal project actions."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import (
    ExtractionProposalModel,
    MeetingModel,
    PersonModel,
    ProjectActionEventModel,
    ProjectActionModel,
    SegmentModel,
    TranscriptModel,
)

ACTION_STATUSES = {"open", "in_progress", "done", "cancelled"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _state(action: ProjectActionModel) -> dict[str, object | None]:
    return {
        "title": action.title,
        "topic_label": action.topic_label,
        "owner_person_id": action.owner_person_id,
        "due_date": action.due_date,
        "status": action.status,
    }


def _ensure_proposal_evidence(
    session: Session, proposal: ExtractionProposalModel
) -> None:
    """Require at least one source segment in the same workspace."""

    if not proposal.evidence_links:
        raise ValueError("An accepted action requires source evidence")
    segment_ids = [link.segment_id for link in proposal.evidence_links]
    available_ids = set(
        session.scalars(
            select(SegmentModel.id)
        .join(TranscriptModel, SegmentModel.transcript_id == TranscriptModel.id)
        .join(MeetingModel, TranscriptModel.meeting_id == MeetingModel.id)
        .where(
            SegmentModel.id.in_(segment_ids),
            MeetingModel.workspace_id == proposal.workspace_id,
        )
        ).all()
    )
    if available_ids != set(segment_ids):
        raise ValueError("Action evidence could not be resolved")


def create_action_from_proposal(
    session: Session,
    *,
    proposal: ExtractionProposalModel,
    actor: str,
) -> ProjectActionModel:
    """Create one open action for an accepted proposal, idempotently."""

    if proposal.review_state != "accepted":
        raise ValueError("Only accepted proposals can become project actions")
    existing = session.scalar(
        select(ProjectActionModel).where(
            ProjectActionModel.source_proposal_id == proposal.id
        )
    )
    if existing is not None:
        if existing.workspace_id != proposal.workspace_id:
            raise ValueError("Action belongs to another workspace")
        return existing
    _ensure_proposal_evidence(session, proposal)
    now = _now()
    action = ProjectActionModel(
        id=f"action-{proposal.id}",
        workspace_id=proposal.workspace_id,
        source_proposal_id=proposal.id,
        title=proposal.action,
        topic_label=proposal.topic_label,
        owner_person_id=None,
        due_date=proposal.due_date,
        status="open",
        created_at=now,
        updated_at=now,
    )
    session.add(action)
    session.flush()
    session.add(
        ProjectActionEventModel(
            id=f"{action.id}:event:1",
            action_id=action.id,
            event_type="created",
            actor=actor,
            old_json=json.dumps({}, sort_keys=True),
            new_json=json.dumps(_state(action), sort_keys=True),
            sequence=1,
            created_at=now,
        )
    )
    return action


def update_action(
    session: Session,
    *,
    action: ProjectActionModel,
    actor: str,
    title: str | None = None,
    topic_label: str | None = None,
    owner_person_id: str | None = None,
    due_date: str | None = None,
    provided_fields: set[str] | None = None,
) -> ProjectActionModel:
    """Apply editable fields as one append-only action event."""

    provided = provided_fields or set()
    if not provided:
        raise ValueError("At least one action field must be provided")
    if title is not None and not title.strip():
        raise ValueError("Action title must not be blank")
    if topic_label is not None and not topic_label.strip():
        raise ValueError("Topic label must not be blank")
    if "owner_person_id" in provided and owner_person_id is not None:
        person = session.get(PersonModel, owner_person_id)
        if person is None or person.workspace_id != action.workspace_id:
            raise ValueError("Owner must belong to the action workspace")

    old_state = _state(action)
    if "title" in provided:
        action.title = title or ""
    if "topic_label" in provided:
        action.topic_label = topic_label or ""
    if "owner_person_id" in provided:
        action.owner_person_id = owner_person_id
    if "due_date" in provided:
        action.due_date = due_date
    if _state(action) == old_state:
        return action
    return _record_event(
        session,
        action=action,
        actor=actor,
        event_type="updated",
        old_state=old_state,
    )


def transition_action(
    session: Session,
    *,
    action: ProjectActionModel,
    actor: str,
    status: str,
) -> ProjectActionModel:
    """Move an action to a valid lifecycle status and record the change."""

    if status not in ACTION_STATUSES:
        raise ValueError(f"Unsupported action status {status!r}")
    if action.status == status:
        return action
    old_state = _state(action)
    action.status = status
    return _record_event(
        session,
        action=action,
        actor=actor,
        event_type="status_changed",
        old_state=old_state,
    )


def _record_event(
    session: Session,
    *,
    action: ProjectActionModel,
    actor: str,
    event_type: str,
    old_state: dict[str, object | None],
) -> ProjectActionModel:
    now = _now()
    sequence = len(action.events) + 1
    action.updated_at = now
    session.add(
        ProjectActionEventModel(
            id=f"{action.id}:event:{sequence}",
            action_id=action.id,
            event_type=event_type,
            actor=actor,
            old_json=json.dumps(old_state, sort_keys=True),
            new_json=json.dumps(_state(action), sort_keys=True),
            sequence=sequence,
            created_at=now,
        )
    )
    return action
