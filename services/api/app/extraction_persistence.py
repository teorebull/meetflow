"""Persistence and review operations for extraction proposals."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from .commitment_events import apply_accepted_proposal_to_commitment_history
from .extraction import (
    ExtractionCandidate,
    ExtractionEvidenceBundle,
    ExtractionProvider,
    build_evidence_bundle,
    validate_evidence_references,
)
from .ingestion.transcript_parser import ParsedSegment
from .models import (
    ExtractionProposalModel,
    ExtractionRunModel,
    MeetingModel,
    ProposalEvidenceLinkModel,
    RecordingModel,
    ReviewActionModel,
    SegmentModel,
    TranscriptCorrectionModel,
)
from .project_actions import create_action_from_proposal


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _candidate_payload(candidate: ExtractionCandidate) -> dict[str, object]:
    return candidate.model_dump(mode="json")


def _proposal_id(run_id: str, candidate: ExtractionCandidate) -> str:
    source_key = ",".join(candidate.source_segment_ids)
    digest = sha256(f"{run_id}:{source_key}".encode("utf-8")).hexdigest()[:16]
    return f"proposal-{digest}"


def _parsed_segments(
    session: Session, workspace_id: str, meeting_id: str | None = None
) -> list[ParsedSegment]:
    query = (
        select(SegmentModel)
        .join(SegmentModel.transcript)
        .join(MeetingModel)
        .where(MeetingModel.workspace_id == workspace_id)
    )
    if meeting_id is not None:
        query = query.where(MeetingModel.id == meeting_id)
    rows = session.execute(
        query.order_by(MeetingModel.started_at, SegmentModel.line_number)
    ).scalars()
    correction_query = (
        select(TranscriptCorrectionModel)
        .join(RecordingModel)
        .where(RecordingModel.workspace_id == workspace_id)
    )
    if meeting_id is not None:
        correction_query = correction_query.where(
            RecordingModel.meeting_id == meeting_id
        )
    corrections = session.scalars(
        correction_query.order_by(
            TranscriptCorrectionModel.created_at,
            TranscriptCorrectionModel.id,
        )
    ).all()
    corrected_text: dict[str, str] = {}
    corrected_speaker: dict[str, str] = {}
    for correction in corrections:
        corrected_text[correction.segment_id] = correction.corrected_text
        if correction.corrected_speaker_person:
            corrected_speaker[correction.segment_id] = (
                correction.corrected_speaker_person.display_name
            )
    return [
        ParsedSegment(
            id=row.id,
            speaker=(
                corrected_speaker.get(row.id)
                or (
                    row.speaker_person.display_name
                    if row.speaker_person
                    else "Unknown"
                )
            ),
            raw_text=corrected_text.get(row.id, row.raw_text),
            line_number=row.line_number,
            timestamp_ms=row.timestamp_ms,
        )
        for row in rows
    ]


def build_workspace_evidence_bundle(
    session: Session,
    workspace_id: str,
    *,
    meeting_id: str | None = None,
    max_segments: int = 40,
    max_characters: int = 12_000,
) -> ExtractionEvidenceBundle:
    """Build a bounded bundle using only evidence from one workspace."""

    return build_evidence_bundle(
        _parsed_segments(session, workspace_id, meeting_id),
        workspace_id=workspace_id,
        max_segments=max_segments,
        max_characters=max_characters,
    )


def create_extraction_run(
    session: Session,
    *,
    workspace_id: str,
    provider: ExtractionProvider,
    run_id: str,
    provider_name: str,
    model: str | None,
    prompt_version: str,
    meeting_id: str | None = None,
) -> ExtractionRunModel:
    """Create one replay-safe run and its proposals for a workspace."""

    existing = session.get(ExtractionRunModel, run_id)
    if existing is not None:
        if existing.workspace_id != workspace_id:
            raise ValueError(f"Extraction run {run_id!r} belongs elsewhere")
        return existing

    bundle = build_workspace_evidence_bundle(
        session, workspace_id, meeting_id=meeting_id
    )
    segments = list(bundle.segments)
    candidates = _run_provider(
        provider,
        segments,
        workspace_id,
        context=bundle.context(),
    )
    validate_evidence_references(candidates, segments)
    segment_by_id = {segment.id: segment for segment in segments}
    now = _now()
    run = ExtractionRunModel(
        id=run_id,
        workspace_id=workspace_id,
        provider=provider_name,
        model=model,
        prompt_version=prompt_version,
        status="completed",
        created_at=now,
    )
    session.add(run)
    for candidate in candidates:
        payload = _candidate_payload(candidate)
        proposal = ExtractionProposalModel(
            id=_proposal_id(run_id, candidate),
            run_id=run_id,
            workspace_id=workspace_id,
            kind=candidate.kind,
            actor_alias=candidate.actor_alias,
            topic_label=candidate.topic_label,
            action=candidate.action,
            due_date=candidate.due_date.isoformat() if candidate.due_date else None,
            due_date_is_explicit=candidate.due_date_is_explicit,
            reason_status=candidate.reason_status,
            reason_text=candidate.reason_text,
            proposed_update_of=candidate.proposed_update_of,
            model_confidence=candidate.model_confidence,
            review_state="proposed",
            original_json=json.dumps(payload, sort_keys=True),
            current_json=json.dumps(payload, sort_keys=True),
            created_at=now,
            updated_at=now,
        )
        session.add(proposal)
        for index, segment_id in enumerate(candidate.source_segment_ids):
            source = segment_by_id[segment_id]
            session.add(
                ProposalEvidenceLinkModel(
                    id=f"{proposal.id}:evidence:{index}",
                    proposal_id=proposal.id,
                    segment_id=segment_id,
                    role="supports",
                    quoted_span=source.raw_text,
                )
            )
    return run


def _run_provider(
    provider: ExtractionProvider,
    segments: Sequence[ParsedSegment],
    workspace_id: str,
    context: dict[str, object] | None = None,
) -> list[ExtractionCandidate]:
    """Run the async provider from the synchronous local application boundary."""

    import asyncio

    async def run() -> list[ExtractionCandidate]:
        provider_context = {"workspace_id": workspace_id}
        if context is not None:
            provider_context.update(context)
        return await provider.extract(segments, provider_context)

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(run())

    # Uvicorn's reload process can import the app while its loop is active.
    # Keep the synchronous persistence boundary safe without nesting event loops.
    with ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(asyncio.run, run()).result()


def review_proposal(
    session: Session,
    *,
    proposal_id: str,
    action: str,
    actor: str,
    edited_candidate: ExtractionCandidate | None = None,
) -> ExtractionProposalModel:
    """Apply one auditable review action without mutating accepted history."""

    proposal = session.get(ExtractionProposalModel, proposal_id)
    if proposal is None:
        raise LookupError(f"Proposal {proposal_id!r} not found")
    if proposal.review_state in {"accepted", "rejected"}:
        if (
            (proposal.review_state == "accepted" and action == "accept")
            or (proposal.review_state == "rejected" and action == "reject")
        ):
            return proposal
        raise ValueError(f"Proposal is already {proposal.review_state}")
    if action not in {"accept", "reject", "edit"}:
        raise ValueError(f"Unsupported review action {action!r}")

    previous_state = proposal.review_state
    payload_json: str | None = None
    if action == "edit":
        if edited_candidate is None:
            raise ValueError("An edited candidate is required")
        evidence = session.scalars(
            select(SegmentModel)
            .join(ProposalEvidenceLinkModel)
            .where(ProposalEvidenceLinkModel.proposal_id == proposal.id)
        ).all()
        validate_evidence_references(
            [edited_candidate],
            [
                ParsedSegment(
                    id=segment.id,
                    speaker=(
                        segment.speaker_person.display_name
                        if segment.speaker_person
                        else "Unknown"
                    ),
                    raw_text=segment.raw_text,
                    line_number=segment.line_number,
                    timestamp_ms=segment.timestamp_ms,
                )
                for segment in evidence
            ],
        )
        payload_json = json.dumps(
            _candidate_payload(edited_candidate), sort_keys=True
        )
        proposal.current_json = payload_json
        proposal.kind = edited_candidate.kind
        proposal.actor_alias = edited_candidate.actor_alias
        proposal.topic_label = edited_candidate.topic_label
        proposal.action = edited_candidate.action
        proposal.due_date = (
            edited_candidate.due_date.isoformat()
            if edited_candidate.due_date
            else None
        )
        proposal.due_date_is_explicit = edited_candidate.due_date_is_explicit
        proposal.reason_status = edited_candidate.reason_status
        proposal.reason_text = edited_candidate.reason_text
        proposal.proposed_update_of = edited_candidate.proposed_update_of
        proposal.model_confidence = edited_candidate.model_confidence
        new_state = "needs_review"
    else:
        new_state = "accepted" if action == "accept" else "rejected"

    proposal.review_state = new_state
    proposal.updated_at = _now()
    if action == "accept":
        apply_accepted_proposal_to_commitment_history(session, proposal=proposal)
        create_action_from_proposal(session, proposal=proposal, actor=actor)
    session.add(
        ReviewActionModel(
            id=f"review-{proposal.id}-{len(proposal.review_actions) + 1}",
            proposal_id=proposal.id,
            actor=actor,
            action=action,
            previous_state=previous_state,
            new_state=new_state,
            payload_json=payload_json,
            created_at=_now(),
        )
    )
    return proposal
