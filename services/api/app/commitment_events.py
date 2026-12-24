"""Apply accepted extraction proposals to append-only commitment history."""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from .commitment_state import project_commitment_state, refresh_commitment_projection
from .matching import ProposalAnalysis, analyze_proposal
from .models import (
    CommitmentEventModel,
    CommitmentModel,
    EvidenceLinkModel,
    ExtractionProposalModel,
    MeetingModel,
)

_STATE_CHANGE_TYPES = {"due_date_changed", "owner_changed", "status_changed"}


def apply_accepted_proposal_to_commitment_history(
    session: Session,
    *,
    proposal: ExtractionProposalModel,
) -> list[CommitmentEventModel]:
    """Append safe commitment events for an accepted proposal.

    Matching remains conservative: only exact commitment matches can change an
    existing timeline, and a new commitment requires an exact canonical topic.
    Existing equivalent evidence is treated as an idempotent replay. Proposals
    from a meeting older than the latest accepted event are rejected rather than
    appended out of chronological order.
    """

    if proposal.review_state != "accepted":
        raise ValueError("Only accepted proposals can update commitment history")
    evidence_links = list(proposal.evidence_links)
    if not evidence_links:
        raise ValueError("Accepted proposal must have source evidence")
    meeting = evidence_links[0].segment.transcript.meeting
    if any(
        link.segment.transcript.meeting.workspace_id != proposal.workspace_id
        for link in evidence_links
    ):
        raise ValueError("Proposal evidence must belong to its workspace")

    analysis = analyze_proposal(session, proposal)
    if analysis.commitment.status == "exact" and analysis.commitment.entity_id:
        return _append_changes(
            session,
            proposal=proposal,
            meeting=meeting,
            analysis=analysis,
            commitment_id=analysis.commitment.entity_id,
        )

    candidate = json.loads(proposal.current_json)
    if candidate["kind"] != "commitment" or analysis.topic.status != "exact":
        return []

    commitment_id = f"commitment-{proposal.id}"
    existing = session.get(CommitmentModel, commitment_id)
    if existing is not None:
        return []
    commitment = CommitmentModel(
        id=commitment_id,
        workspace_id=proposal.workspace_id,
        topic_id=analysis.topic.entity_id,
        action=proposal.action,
        current_owner_person_id=analysis.actor.entity_id
        if analysis.actor.status == "exact"
        else None,
        current_due_date=proposal.due_date,
        current_status="open",
    )
    session.add(commitment)
    session.flush()
    event = _new_event(
        session,
        proposal=proposal,
        commitment=commitment,
        meeting=meeting,
        event_type="created",
        actor_id=analysis.actor.entity_id
        if analysis.actor.status == "exact"
        else None,
        old_value={},
        new_value={
            "action": proposal.action,
            "owner_person_id": commitment.current_owner_person_id,
            "due_date": proposal.due_date,
            "status": "open",
        },
    )
    refresh_commitment_projection(session, commitment)
    return [event]


def _append_changes(
    session: Session,
    *,
    proposal: ExtractionProposalModel,
    meeting: MeetingModel,
    analysis: ProposalAnalysis,
    commitment_id: str,
) -> list[CommitmentEventModel]:
    commitment = session.get(CommitmentModel, commitment_id)
    if commitment is None or commitment.workspace_id != proposal.workspace_id:
        raise ValueError("Matched commitment does not belong to the proposal workspace")
    if _matches_existing_creation(
        session,
        proposal=proposal,
        commitment=commitment,
        meeting=meeting,
        analysis=analysis,
    ):
        return []
    changes = [
        change
        for change in analysis.changes
        if change.change_type in _STATE_CHANGE_TYPES
    ]
    if not changes:
        return []

    latest_meeting = session.scalar(
        select(MeetingModel)
        .join(CommitmentEventModel, CommitmentEventModel.meeting_id == MeetingModel.id)
        .where(CommitmentEventModel.commitment_id == commitment.id)
        .order_by(MeetingModel.started_at.desc(), CommitmentEventModel.sequence.desc())
        .limit(1)
    )
    if latest_meeting is not None and meeting.started_at < latest_meeting.started_at:
        raise ValueError(
            "Cannot append a commitment event from before later accepted history"
        )

    projected = project_commitment_state(session, commitment.id)
    current_values: dict[str, object] = {
        "due_date": projected.due_date,
        "owner_person_id": projected.owner_person_id,
        "status": projected.status,
    }
    appended: list[CommitmentEventModel] = []
    for index, change in enumerate(changes, start=1):
        event_type = change.change_type
        old_value = dict(change.old_value)
        new_value = dict(change.new_value)
        if _equivalent_event_exists(
            session,
            commitment_id=commitment.id,
            meeting_id=meeting.id,
            event_type=event_type,
            old_value=old_value,
            new_value=new_value,
            segment_ids={link.segment_id for link in proposal.evidence_links},
        ):
            continue
        _validate_current_value(current_values, event_type, old_value)
        event = _new_event(
            session,
            proposal=proposal,
            commitment=commitment,
            meeting=meeting,
            event_type=event_type,
            actor_id=analysis.actor.entity_id
            if analysis.actor.status == "exact"
            else None,
            old_value=old_value,
            new_value=new_value,
            suffix=str(index),
        )
        appended.append(event)
        _apply_projected_change(current_values, event_type, new_value)

    if appended:
        refresh_commitment_projection(session, commitment)
    return appended


def _matches_existing_creation(
    session: Session,
    *,
    proposal: ExtractionProposalModel,
    commitment: CommitmentModel,
    meeting: MeetingModel,
    analysis: ProposalAnalysis,
) -> bool:
    candidate = json.loads(proposal.current_json)
    expected = {
        "action": proposal.action,
        "owner_person_id": (
            analysis.actor.entity_id if analysis.actor.status == "exact" else None
        ),
        "due_date": proposal.due_date,
        "status": "open",
    }
    events = session.scalars(
        select(CommitmentEventModel).where(
            CommitmentEventModel.commitment_id == commitment.id,
            CommitmentEventModel.meeting_id == meeting.id,
            CommitmentEventModel.event_type == "created",
            CommitmentEventModel.review_state == "accepted",
        )
    ).all()
    proposal_segments = {link.segment_id for link in proposal.evidence_links}
    for event in events:
        linked_ids = set(
            session.scalars(
                select(EvidenceLinkModel.segment_id).where(
                    EvidenceLinkModel.commitment_event_id == event.id
                )
            ).all()
        )
        if linked_ids == proposal_segments and json.loads(event.new_json) == expected:
            return candidate["kind"] == "commitment"
    return False


def _validate_current_value(
    current_values: dict[str, object], event_type: str, old_value: dict[str, object]
) -> None:
    field = {
        "due_date_changed": "due_date",
        "owner_changed": "owner_person_id",
        "status_changed": "status",
    }[event_type]
    current = current_values[field]
    if old_value.get(field) != current:
        raise ValueError(f"Stale previous {field} in accepted proposal")


def _apply_projected_change(
    current_values: dict[str, object], event_type: str, new_value: dict[str, object]
) -> None:
    field = {
        "due_date_changed": "due_date",
        "owner_changed": "owner_person_id",
        "status_changed": "status",
    }[event_type]
    current_values[field] = new_value.get(field)


def _equivalent_event_exists(
    session: Session,
    *,
    commitment_id: str,
    meeting_id: str,
    event_type: str,
    old_value: dict[str, object],
    new_value: dict[str, object],
    segment_ids: set[str],
) -> bool:
    events = session.scalars(
        select(CommitmentEventModel).where(
            CommitmentEventModel.commitment_id == commitment_id,
            CommitmentEventModel.meeting_id == meeting_id,
            CommitmentEventModel.event_type == event_type,
            CommitmentEventModel.review_state == "accepted",
        )
    ).all()
    for event in events:
        if (
            json.loads(event.old_json) != old_value
            or json.loads(event.new_json) != new_value
        ):
            continue
        linked_ids = set(
            session.scalars(
                select(EvidenceLinkModel.segment_id).where(
                    EvidenceLinkModel.commitment_event_id == event.id
                )
            ).all()
        )
        if linked_ids == segment_ids:
            return True
    return False


def _new_event(
    session: Session,
    *,
    proposal: ExtractionProposalModel,
    commitment: CommitmentModel,
    meeting: MeetingModel,
    event_type: str,
    actor_id: str | None,
    old_value: dict[str, object],
    new_value: dict[str, object],
    suffix: str = "1",
) -> CommitmentEventModel:
    event_id = f"proposal-{proposal.id}:commitment-event:{suffix}"
    existing = session.get(CommitmentEventModel, event_id)
    if existing is not None:
        return existing
    max_sequence = session.scalar(
        select(CommitmentEventModel.sequence)
        .where(CommitmentEventModel.commitment_id == commitment.id)
        .order_by(CommitmentEventModel.sequence.desc())
        .limit(1)
    )
    event = CommitmentEventModel(
        id=event_id,
        commitment_id=commitment.id,
        event_type=event_type,
        meeting_id=meeting.id,
        actor_id=actor_id,
        old_json=json.dumps(old_value, sort_keys=True),
        new_json=json.dumps(new_value, sort_keys=True),
        reason_status=proposal.reason_status,
        reason_text=proposal.reason_text,
        review_state="accepted",
        sequence=(max_sequence or 0) + 1,
    )
    session.add(event)
    session.flush()
    for index, link in enumerate(proposal.evidence_links):
        session.add(
            EvidenceLinkModel(
                id=f"{event.id}:evidence:{index}",
                commitment_event_id=event.id,
                segment_id=link.segment_id,
                role="supports",
                quoted_span=link.quoted_span or link.segment.raw_text,
            )
        )
    return event
