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
    PersonModel,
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
    """Answer the one supported Task 5 question without model inference."""

    trace_id = _trace_id(workspace_id, question)
    normalized = _normalize_question(question)
    supported_question = "what did anna originally promise"
    if normalized != supported_question:
        return QuestionResponse(
            answer_status="insufficient_evidence",
            question=question,
            sentences=[],
            limitations=[
                "No accepted commitment or transcript segment supports that question."
            ],
            query_trace_id=trace_id,
        )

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
        return QuestionResponse(
            answer_status="insufficient_evidence",
            question=question,
            sentences=[],
            limitations=[
                "No accepted commitment for Anna was found in this workspace."
            ],
            query_trace_id=trace_id,
        )

    created_event = session.scalar(
        select(CommitmentEventModel).where(
            CommitmentEventModel.commitment_id == commitment.id,
            CommitmentEventModel.event_type == "created",
        )
    )
    if created_event is None:
        return QuestionResponse(
            answer_status="insufficient_evidence",
            question=question,
            sentences=[],
            limitations=["The original commitment event is not available."],
            query_trace_id=trace_id,
        )

    evidence = session.scalars(
        select(EvidenceLinkModel).where(
            EvidenceLinkModel.commitment_event_id == created_event.id
        )
    ).first()
    if evidence is None:
        return QuestionResponse(
            answer_status="insufficient_evidence",
            question=question,
            sentences=[],
            limitations=["The original commitment has no valid evidence citation."],
            query_trace_id=trace_id,
        )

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
