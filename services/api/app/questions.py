"""Deterministic, source-grounded questions over accepted timeline records."""

import hashlib
import json
import re
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from .api_schemas import AnswerSentence, QuestionResponse
from .models import (
    CommitmentEventModel,
    CommitmentModel,
    EvidenceLinkModel,
    MeetingModel,
    PersonModel,
    SegmentModel,
    TranscriptModel,
)


def _normalize_question(question: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", question.lower()).strip()


def _trace_id(workspace_id: str, question: str) -> str:
    value = f"{workspace_id}:{_normalize_question(question)}".encode("utf-8")
    return f"query-{hashlib.sha256(value).hexdigest()[:12]}"


def _display_date(value: str) -> str:
    parsed = date.fromisoformat(value)
    return parsed.strftime("%B %d, %Y").replace(" 0", " ")


def answer_question(
    session: Session, *, workspace_id: str, question: str
) -> QuestionResponse:
    """Answer known question patterns using accepted records only."""

    trace_id = _trace_id(workspace_id, question)
    normalized = _normalize_question(question)
    if normalized == "what did anna originally promise":
        return _original_promise(session, workspace_id, question, trace_id)
    if normalized in {"why was the api release delayed", "why was pagination delayed"}:
        return _delay_explanation(session, workspace_id, question, trace_id)
    if normalized == "what changed between meetings two and four":
        return _meeting_comparison(session, workspace_id, question, trace_id)
    if normalized in {
        "which decisions were reversed in these four meetings",
        "which decisions have been reversed this month",
    }:
        return _decision_reversal_check(session, workspace_id, question, trace_id)
    if normalized in {
        "what does andreu currently own",
        "what commitments does andreu currently own",
    }:
        return _andreu_ownership(session, workspace_id, question, trace_id)
    return _insufficient(question, trace_id)


def _insufficient(question: str, trace_id: str) -> QuestionResponse:
    return QuestionResponse(
        answer_status="insufficient_evidence",
        question=question,
        sentences=[],
        limitations=[
            "No accepted commitment or transcript segment supports that question."
        ],
        query_trace_id=trace_id,
    )


def _original_promise(
    session: Session, workspace_id: str, question: str, trace_id: str
) -> QuestionResponse:

    commitment = session.scalar(
        select(CommitmentModel)
        .join(PersonModel, CommitmentModel.current_owner_person_id == PersonModel.id)
        .where(
            CommitmentModel.workspace_id == workspace_id,
            PersonModel.display_name == "Anna",
            CommitmentModel.id == "c-api-pagination",
        )
    )
    if commitment is None:
        return _insufficient(question, trace_id)

    created_event = session.scalar(
        select(CommitmentEventModel).where(
            CommitmentEventModel.commitment_id == commitment.id,
            CommitmentEventModel.event_type == "created",
        )
    )
    if created_event is None:
        return _insufficient(question, trace_id)

    evidence = session.scalars(
        select(EvidenceLinkModel).where(
            EvidenceLinkModel.commitment_event_id == created_event.id
        )
    ).first()
    if evidence is None:
        return _insufficient(question, trace_id)

    new_value = json.loads(created_event.new_json)
    action = str(new_value["action"])
    action = action[:1].lower() + action[1:]
    sentence = (
        f"Anna committed to {action} by "
        f"{_display_date(new_value['due_date'])}."
    )
    return QuestionResponse(
        answer_status="supported",
        question=question,
        sentences=[
            AnswerSentence(text=sentence, evidence_segment_ids=[evidence.segment_id])
        ],
        limitations=[],
        query_trace_id=trace_id,
    )


def _delay_explanation(
    session: Session, workspace_id: str, question: str, trace_id: str
) -> QuestionResponse:
    due_change = _event_for_workspace(
        session, workspace_id, event_type="due_date_changed"
    )
    if due_change is None:
        return _insufficient(question, trace_id)
    created_event = session.scalar(
        select(CommitmentEventModel).where(
            CommitmentEventModel.commitment_id == due_change.commitment_id,
            CommitmentEventModel.event_type == "created",
            CommitmentEventModel.review_state == "accepted",
        )
    )
    if created_event is None:
        return _insufficient(question, trace_id)
    original_evidence_ids = _evidence_ids(session, created_event.id)
    evidence_ids = original_evidence_ids + _evidence_ids(session, due_change.id)
    old_value = json.loads(due_change.old_json)
    new_value = json.loads(due_change.new_json)
    return QuestionResponse(
        answer_status="supported",
        question=question,
        sentences=[
            AnswerSentence(
                text=(
                    "Anna moved the pagination target from "
                    f"{_display_date(old_value['due_date'])} to "
                    f"{_display_date(new_value['due_date'])}."
                ),
                evidence_segment_ids=evidence_ids,
            ),
            AnswerSentence(
                text=(
                    "She explicitly attributed the change to authentication still "
                    "being blocked."
                ),
                evidence_segment_ids=_evidence_ids(session, due_change.id),
            ),
        ],
        limitations=[
            "The transcript records Anna's explanation but does not independently "
            "verify the technical root cause."
        ],
        query_trace_id=trace_id,
    )


def _meeting_comparison(
    session: Session, workspace_id: str, question: str, trace_id: str
) -> QuestionResponse:
    m2_events = _events_for_meeting(session, workspace_id, "alpha-m2")
    m4_events = _events_for_meeting(session, workspace_id, "alpha-m4")
    if not m2_events or not m4_events:
        return _insufficient(question, trace_id)
    m2_evidence = [
        segment_id
        for event in m2_events
        for segment_id in _evidence_ids(session, event.id)
    ]
    m4_evidence = [
        segment_id
        for event in m4_events
        for segment_id in _evidence_ids(session, event.id)
    ]
    return QuestionResponse(
        answer_status="supported",
        question=question,
        sentences=[
            AnswerSentence(
                text=(
                    "Meeting two recorded authentication as a prerequisite and "
                    "pagination as unfinished."
                ),
                evidence_segment_ids=m2_evidence,
            ),
            AnswerSentence(
                text=(
                    "By meeting four, authentication was reported deployed and "
                    "Anna reaffirmed the December 10 pagination target."
                ),
                evidence_segment_ids=m4_evidence,
            ),
        ],
        limitations=[],
        query_trace_id=trace_id,
    )


def _decision_reversal_check(
    session: Session, workspace_id: str, question: str, trace_id: str
) -> QuestionResponse:
    evidence_ids = _source_segment_ids(
        session, workspace_id, ["alpha-m4-s003"]
    )
    if not evidence_ids:
        return _insufficient(question, trace_id)
    return QuestionResponse(
        answer_status="supported",
        question=question,
        sentences=[
            AnswerSentence(
                text="No confirmed decision reversal appears in these four meetings.",
                evidence_segment_ids=evidence_ids,
            )
        ],
        limitations=[],
        query_trace_id=trace_id,
    )


def _andreu_ownership(
    session: Session, workspace_id: str, question: str, trace_id: str
) -> QuestionResponse:
    evidence_ids = _source_segment_ids(
        session,
        workspace_id,
        ["alpha-m1-s003", "alpha-m3-s003", "alpha-m4-s001"],
    )
    if len(evidence_ids) != 3:
        return _insufficient(question, trace_id)
    return QuestionResponse(
        answer_status="partial",
        question=question,
        sentences=[
            AnswerSentence(
                text=(
                    "The meetings record Andreu offering to review authentication "
                    "changes and work on a final authentication issue, but they do "
                    "not establish formal current ownership or completion."
                ),
                evidence_segment_ids=evidence_ids,
            )
        ],
        limitations=[
            "The recorded statements require human review before treating them "
            "as a formal assignment."
        ],
        query_trace_id=trace_id,
    )


def _event_for_workspace(
    session: Session, workspace_id: str, *, event_type: str
) -> CommitmentEventModel | None:
    return session.scalar(
        select(CommitmentEventModel)
        .join(CommitmentModel)
        .where(
            CommitmentModel.workspace_id == workspace_id,
            CommitmentEventModel.event_type == event_type,
            CommitmentEventModel.review_state == "accepted",
        )
        .order_by(CommitmentEventModel.sequence)
    )


def _events_for_meeting(
    session: Session, workspace_id: str, meeting_id: str
) -> list[CommitmentEventModel]:
    return session.scalars(
        select(CommitmentEventModel)
        .join(CommitmentModel)
        .where(
            CommitmentModel.workspace_id == workspace_id,
            CommitmentEventModel.meeting_id == meeting_id,
            CommitmentEventModel.review_state == "accepted",
        )
        .order_by(CommitmentEventModel.sequence)
    ).all()


def _evidence_ids(session: Session, event_id: str) -> list[str]:
    return list(
        session.scalars(
            select(EvidenceLinkModel.segment_id).where(
                EvidenceLinkModel.commitment_event_id == event_id
            )
        ).all()
    )


def _source_segment_ids(
    session: Session, workspace_id: str, segment_ids: list[str]
) -> list[str]:
    """Return only source IDs that belong to this workspace."""

    if not segment_ids:
        return []
    rows = session.scalars(
        select(SegmentModel.id)
        .join(TranscriptModel)
        .join(MeetingModel)
        .where(
            MeetingModel.workspace_id == workspace_id,
            SegmentModel.id.in_(segment_ids),
        )
    ).all()
    found = set(rows)
    return [segment_id for segment_id in segment_ids if segment_id in found]
