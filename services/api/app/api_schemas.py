"""Request and response schemas for persistence API routes."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .schemas import Segment


class MeetingImportRequest(BaseModel):
    meeting_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    started_at: datetime
    timezone: str = Field(min_length=1)
    transcript_text: str = Field(min_length=1)
    workspace_name: str | None = None


class MeetingSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    started_at: datetime
    timezone: str
    segment_count: int


class MeetingImportResponse(BaseModel):
    status: Literal["created", "duplicate"]
    meeting: MeetingSummary


class MeetingListResponse(BaseModel):
    meetings: list[MeetingSummary]


class SegmentListResponse(BaseModel):
    meeting_id: str
    segments: list[Segment]


class EvidenceLinkResponse(BaseModel):
    id: str
    segment_id: str
    meeting_id: str
    speaker: str
    raw_text: str
    line_number: int
    timestamp_ms: int
    role: str
    quoted_span: str | None


class TimelineEventResponse(BaseModel):
    id: str
    event_type: str
    meeting_id: str
    actor_id: str | None
    actor_name: str | None
    old_value: dict[str, object]
    new_value: dict[str, object]
    reason_status: str
    reason_text: str | None
    review_state: str
    sequence: int
    evidence: list[EvidenceLinkResponse]


class CommitmentTimelineResponse(BaseModel):
    commitment_id: str
    topic_id: str
    topic_label: str
    action: str
    current_owner_id: str | None
    current_owner_name: str | None
    current_due_date: str | None
    current_status: str
    events: list[TimelineEventResponse]


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1)


class AnswerSentence(BaseModel):
    text: str
    evidence_segment_ids: list[str]


class QuestionResponse(BaseModel):
    answer_status: Literal["supported", "partial", "insufficient_evidence"]
    question: str
    sentences: list[AnswerSentence]
    limitations: list[str]
    query_trace_id: str
