"""Conservative proposal matching and change detection."""

from __future__ import annotations

import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from .extraction import ExtractionCandidate
from .models import (
    CommitmentEventModel,
    CommitmentModel,
    ExtractionProposalModel,
    MeetingModel,
    PersonModel,
    TopicModel,
)

MatchStatus = Literal["exact", "suggested", "ambiguous", "unmatched"]
ChangeType = Literal[
    "new_commitment",
    "due_date_changed",
    "owner_changed",
    "status_changed",
    "reversal",
    "dependency",
    "no_change",
]


class EntityMatch(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: MatchStatus
    entity_id: str | None = None
    label: str | None = None
    reason: str


class ChangeSuggestion(BaseModel):
    model_config = ConfigDict(frozen=True)

    change_type: ChangeType
    target_id: str | None = None
    old_value: dict[str, object]
    new_value: dict[str, object]
    reason_status: Literal["explicit", "inferred_unconfirmed", "unknown"]
    explanation: str


class ProposalAnalysis(BaseModel):
    model_config = ConfigDict(frozen=True)

    actor: EntityMatch
    topic: EntityMatch
    commitment: EntityMatch
    changes: tuple[ChangeSuggestion, ...]


def _normalize(value: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", value.lower()))


def _exact_match(
    value: str | None,
    rows: list[tuple[str, str]],
    entity_name: str,
) -> EntityMatch:
    if not value:
        return EntityMatch(
            status="unmatched", reason=f"No {entity_name} was stated in the proposal"
        )
    normalized = _normalize(value)
    matches = [
        (entity_id, label)
        for entity_id, label in rows
        if _normalize(label) == normalized
    ]
    if len(matches) == 1:
        entity_id, label = matches[0]
        return EntityMatch(
            status="exact",
            entity_id=entity_id,
            label=label,
            reason="Exact canonical match",
        )
    if len(matches) > 1:
        return EntityMatch(
            status="ambiguous",
            label=value,
            reason=f"Multiple {entity_name} records have the same normalized name",
        )
    return EntityMatch(
        status="unmatched",
        label=value,
        reason=f"No canonical {entity_name} matched exactly",
    )


def _candidate_from_proposal(proposal: ExtractionProposalModel) -> ExtractionCandidate:
    return ExtractionCandidate.model_validate(json.loads(proposal.current_json))


def analyze_proposal(
    session: Session, proposal: ExtractionProposalModel
) -> ProposalAnalysis:
    """Match one proposal and suggest changes without writing project history."""

    candidate = _candidate_from_proposal(proposal)
    people = session.scalars(
        select(PersonModel).where(PersonModel.workspace_id == proposal.workspace_id)
    ).all()
    topics = session.scalars(
        select(TopicModel).where(TopicModel.workspace_id == proposal.workspace_id)
    ).all()
    commitments = session.scalars(
        select(CommitmentModel).where(
            CommitmentModel.workspace_id == proposal.workspace_id
        )
    ).all()

    actor = _exact_match(
        candidate.actor_alias,
        [(person.id, person.display_name) for person in people],
        "person",
    )
    topic = _exact_match(
        candidate.topic_label,
        [(item.id, item.label) for item in topics],
        "topic",
    )

    commitment = _match_commitment(candidate, commitments, topic)
    changes = _detect_changes(
        session, proposal, candidate, actor, topic, commitment, commitments
    )
    return ProposalAnalysis(
        actor=actor, topic=topic, commitment=commitment, changes=tuple(changes)
    )


def _match_commitment(
    candidate: ExtractionCandidate,
    commitments: list[CommitmentModel],
    topic: EntityMatch,
) -> EntityMatch:
    if candidate.proposed_update_of:
        matches = [
            commitment
            for commitment in commitments
            if commitment.id == candidate.proposed_update_of
        ]
        if len(matches) == 1:
            return EntityMatch(
                status="exact",
                entity_id=matches[0].id,
                label=matches[0].action,
                reason="Proposal explicitly names the commitment being updated",
            )
        return EntityMatch(
            status="unmatched",
            entity_id=candidate.proposed_update_of,
            reason="The proposed commitment ID does not exist in this workspace",
        )

    topic_matches = [
        commitment
        for commitment in commitments
        if topic.entity_id == commitment.topic_id
    ]
    if len(topic_matches) == 1:
        return EntityMatch(
            status="exact",
            entity_id=topic_matches[0].id,
            label=topic_matches[0].action,
            reason="One commitment exists for the exact canonical topic",
        )
    if len(topic_matches) > 1:
        return EntityMatch(
            status="ambiguous",
            label=candidate.topic_label,
            reason="Multiple commitments share the canonical topic",
        )

    if candidate.kind == "blocker":
        candidate_words = set(_normalize(candidate.action).split())
        candidates = []
        for commitment in commitments:
            commitment_words = set(
                _normalize(f"{commitment.topic.label} {commitment.action}").split()
            )
            overlap = candidate_words & commitment_words - {"the", "to", "and", "is"}
            if overlap:
                candidates.append((commitment, overlap))
        if len(candidates) == 1:
            commitment, overlap = candidates[0]
            return EntityMatch(
                status="suggested",
                entity_id=commitment.id,
                label=commitment.action,
                reason=(
                    "Dependency target suggested from explicit shared wording "
                    f"({', '.join(sorted(overlap))}); review required"
                ),
            )
    return EntityMatch(
        status="unmatched",
        label=candidate.topic_label,
        reason="No safe commitment match",
    )


def _detect_changes(
    session: Session,
    proposal: ExtractionProposalModel,
    candidate: ExtractionCandidate,
    actor: EntityMatch,
    topic: EntityMatch,
    commitment: EntityMatch,
    commitments: list[CommitmentModel],
) -> list[ChangeSuggestion]:
    if candidate.kind == "blocker" and commitment.status == "suggested":
        return [
            ChangeSuggestion(
                change_type="dependency",
                target_id=commitment.entity_id,
                old_value={"dependency": None},
                new_value={"dependency_topic": candidate.topic_label},
                reason_status="inferred_unconfirmed",
                explanation=(
                    "The prerequisite is explicit, but the target commitment is "
                    "suggested from wording and the causal link is unconfirmed."
                ),
            )
        ]

    if candidate.kind == "decision" and any(
        word in _normalize(candidate.action).split()
        for word in ("reverse", "reversed", "supersede")
    ):
        return [
            ChangeSuggestion(
                change_type="reversal",
                target_id=topic.entity_id,
                old_value={"status": "accepted"},
                new_value={"status": "reversed"},
                reason_status="explicit",
                explanation="The proposal uses explicit reversal language.",
            )
        ]

    if candidate.kind == "commitment" and commitment.status == "unmatched":
        return [
            ChangeSuggestion(
                change_type="new_commitment",
                old_value={},
                new_value={"topic_label": candidate.topic_label},
                reason_status="unknown",
                explanation="No existing commitment was matched safely.",
            )
        ]

    target = next(
        (item for item in commitments if item.id == commitment.entity_id), None
    )
    if target is None:
        return [
            ChangeSuggestion(
                change_type="no_change",
                target_id=commitment.entity_id,
                old_value={},
                new_value={},
                reason_status="unknown",
                explanation="No comparable existing commitment state was found.",
            )
        ]

    previous_state = _state_before_proposal(session, proposal, target)
    changes: list[ChangeSuggestion] = []
    if (
        candidate.due_date
        and candidate.due_date.isoformat() != previous_state["due_date"]
    ):
        changes.append(
            ChangeSuggestion(
                change_type="due_date_changed",
                target_id=target.id,
                old_value={"due_date": previous_state["due_date"]},
                new_value={"due_date": candidate.due_date.isoformat()},
                reason_status=(
                    "explicit" if candidate.due_date_is_explicit else "unknown"
                ),
                explanation="The proposal contains a different parsed due date.",
            )
        )
    if (
        actor.status == "exact"
        and actor.entity_id != previous_state["owner_person_id"]
    ):
        changes.append(
            ChangeSuggestion(
                change_type="owner_changed",
                target_id=target.id,
                old_value={"owner_person_id": previous_state["owner_person_id"]},
                new_value={"owner_person_id": actor.entity_id},
                reason_status="explicit",
                explanation="The proposal names a different canonical person.",
            )
        )

    status = _status_from_action(candidate.action)
    if status and status != previous_state["status"]:
        changes.append(
            ChangeSuggestion(
                change_type="status_changed",
                target_id=target.id,
                old_value={"status": previous_state["status"]},
                new_value={"status": status},
                reason_status="explicit",
                explanation="The proposal uses a deterministic status phrase.",
            )
        )
    if not changes:
        changes.append(
            ChangeSuggestion(
                change_type="no_change",
                target_id=target.id,
                old_value={},
                new_value={},
                reason_status="unknown",
                explanation=(
                    "The proposal does not safely change the matched commitment."
                ),
            )
        )
    return changes


def _state_before_proposal(
    session: Session,
    proposal: ExtractionProposalModel,
    target: CommitmentModel,
) -> dict[str, str | None]:
    """Replay accepted events strictly before the proposal's meeting."""

    evidence = proposal.evidence_links[0] if proposal.evidence_links else None
    if evidence is None:
        return {
            "owner_person_id": target.current_owner_person_id,
            "due_date": target.current_due_date,
            "status": target.current_status,
        }
    meeting = evidence.segment.transcript.meeting
    events = session.scalars(
        select(CommitmentEventModel)
        .join(CommitmentEventModel.meeting)
        .where(
            CommitmentEventModel.commitment_id == target.id,
            CommitmentEventModel.review_state == "accepted",
            MeetingModel.started_at < meeting.started_at,
        )
        .order_by(CommitmentEventModel.sequence, CommitmentEventModel.id)
    ).all()
    state: dict[str, str | None] = {
        "owner_person_id": None,
        "due_date": None,
        "status": "unknown",
    }
    for event in events:
        old = json.loads(event.old_json)
        new = json.loads(event.new_json)
        if event.event_type == "created":
            state["owner_person_id"] = new.get("owner_person_id", event.actor_id)
            state["due_date"] = new.get("due_date")
            state["status"] = new.get("status", "open")
        elif event.event_type == "due_date_changed":
            state["due_date"] = new.get("due_date")
        elif event.event_type == "owner_changed":
            state["owner_person_id"] = new.get("owner_person_id")
        elif event.event_type == "status_changed":
            state["status"] = new.get("status")
        elif event.event_type == "due_date_reaffirmed":
            state["due_date"] = old.get("due_date")
    return state


def _status_from_action(action: str) -> str | None:
    normalized = _normalize(action)
    if "not finished" in normalized or "progressing" in normalized:
        return "in_progress"
    if any(word in normalized.split() for word in ("finished", "completed")):
        return "completed"
    if "blocked" in normalized:
        return "blocked"
    if any(word in normalized.split() for word in ("cancelled", "canceled")):
        return "canceled"
    return None
