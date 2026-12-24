"""Workspace activity graph data built from relevant, evidence-linked records."""

from __future__ import annotations

import json
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from .api_schemas import (
    ActivityGraphCellResponse,
    ActivityGraphItemResponse,
    ActivityGraphMeetingResponse,
    ActivityGraphPersonResponse,
    ActivityGraphResponse,
    EvidenceLinkResponse,
)
from .models import (
    CommitmentEventModel,
    CommitmentModel,
    ExtractionProposalModel,
    MeetingModel,
    SegmentModel,
    TranscriptModel,
)

PERSON_COLORS = (
    "#6b63d9",
    "#2d8c91",
    "#d17a35",
    "#c65372",
    "#4e8a4b",
    "#8a5bb5",
)


def build_activity_graph(session: Session, workspace_id: str) -> ActivityGraphResponse:
    meetings = session.scalars(
        select(MeetingModel)
        .where(MeetingModel.workspace_id == workspace_id)
        .order_by(MeetingModel.started_at, MeetingModel.id)
    ).all()
    meeting_responses = [
        ActivityGraphMeetingResponse(
            id=meeting.id,
            title=meeting.title,
            started_at=meeting.started_at,
            timezone=meeting.timezone,
        )
        for meeting in meetings
    ]

    people: dict[str, str] = {}
    for segment in session.scalars(
        select(SegmentModel)
        .join(TranscriptModel)
        .join(MeetingModel)
        .where(MeetingModel.workspace_id == workspace_id)
        .order_by(MeetingModel.started_at, SegmentModel.line_number)
    ).all():
        if segment.speaker_person is None:
            people.setdefault("unknown", "Unknown speaker")
        else:
            people.setdefault(
                segment.speaker_person.id, segment.speaker_person.display_name
            )

    cells: dict[tuple[str, str], list[ActivityGraphItemResponse]] = defaultdict(list)
    accepted_evidence: set[frozenset[str]] = set()
    accepted_events = session.scalars(
        select(CommitmentEventModel)
        .join(CommitmentModel)
        .join(MeetingModel, CommitmentEventModel.meeting_id == MeetingModel.id)
        .where(
            CommitmentModel.workspace_id == workspace_id,
            CommitmentEventModel.review_state == "accepted",
        )
        .order_by(MeetingModel.started_at, CommitmentEventModel.sequence)
    ).all()
    for event in accepted_events:
        evidence = _evidence_response(event.evidence_links, event.meeting_id)
        evidence_ids = frozenset(item.segment_id for item in evidence)
        if evidence_ids:
            accepted_evidence.add(evidence_ids)
        grouped = _group_evidence(evidence, people)
        commitment = event.commitment
        for person_id, person_evidence in grouped.items():
            cells[(event.meeting_id, person_id)].append(
                ActivityGraphItemResponse(
                    id=f"event:{event.id}:{person_id}",
                    statement_type=event.event_type,
                    title=event.event_type.replace("_", " ").title(),
                    detail=commitment.action,
                    topic_label=commitment.topic.label,
                    commitment_id=commitment.id,
                    review_state=event.review_state,
                    reason_status=event.reason_status,
                    reason_text=event.reason_text,
                    evidence=person_evidence,
                )
            )

    proposals = session.scalars(
        select(ExtractionProposalModel)
        .join(ExtractionProposalModel.run)
        .where(
            ExtractionProposalModel.workspace_id == workspace_id,
            ExtractionProposalModel.review_state.in_(["proposed", "needs_review"]),
        )
    ).all()
    for proposal in proposals:
        evidence = _evidence_response(
            proposal.evidence_links,
            proposal.evidence_links[0].segment.transcript.meeting_id
            if proposal.evidence_links
            else "",
        )
        if frozenset(item.segment_id for item in evidence) in accepted_evidence:
            continue
        candidate = json.loads(proposal.current_json)
        grouped = _group_evidence(evidence, people)
        for person_id, person_evidence in grouped.items():
            cells[(person_evidence[0].meeting_id, person_id)].append(
                ActivityGraphItemResponse(
                    id=f"proposal:{proposal.id}:{person_id}",
                    statement_type=str(candidate["kind"]),
                    title=str(candidate["kind"]).replace("_", " ").title(),
                    detail=proposal.action,
                    topic_label=proposal.topic_label,
                    commitment_id=proposal.proposed_update_of,
                    review_state=proposal.review_state,
                    reason_status=proposal.reason_status,
                    reason_text=proposal.reason_text,
                    evidence=person_evidence,
                )
            )

    ordered_people = sorted(people.items(), key=lambda item: (item[1], item[0]))
    person_responses = [
        ActivityGraphPersonResponse(
            id=person_id,
            name=name,
            color=PERSON_COLORS[index % len(PERSON_COLORS)],
        )
        for index, (person_id, name) in enumerate(ordered_people)
    ]
    cell_responses = [
        ActivityGraphCellResponse(
            meeting_id=meeting_id,
            person_id=person_id,
            count=len(items),
            items=sorted(items, key=lambda item: item.id),
        )
        for (meeting_id, person_id), items in sorted(
            cells.items(), key=lambda item: (item[0][0], item[0][1])
        )
    ]
    return ActivityGraphResponse(
        meetings=meeting_responses,
        people=person_responses,
        cells=cell_responses,
    )


def _evidence_response(
    links: list[object], meeting_id: str
) -> list[EvidenceLinkResponse]:
    return [
        EvidenceLinkResponse(
            id=link.id,
            segment_id=link.segment.id,
            meeting_id=meeting_id,
            speaker=(
                link.segment.speaker_person.display_name
                if link.segment.speaker_person is not None
                else "Unknown speaker"
            ),
            raw_text=link.segment.raw_text,
            line_number=link.segment.line_number,
            timestamp_ms=link.segment.timestamp_ms,
            role=link.role,
            quoted_span=link.quoted_span,
        )
        for link in links
    ]


def _group_evidence(
    evidence: list[EvidenceLinkResponse],
    people: dict[str, str],
) -> dict[str, list[EvidenceLinkResponse]]:
    grouped: dict[str, list[EvidenceLinkResponse]] = defaultdict(list)
    person_ids_by_name = {name: person_id for person_id, name in people.items()}
    for item in evidence:
        grouped[person_ids_by_name.get(item.speaker, "unknown")].append(item)
    return grouped
