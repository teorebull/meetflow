"""Request and response schemas for persistence API routes."""

from datetime import date, datetime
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
    source_format: Literal["text", "teams_vtt"] = "text"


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


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    version: str


class OllamaModelResponse(BaseModel):
    name: str
    size: int | None = None
    modified_at: str | None = None


class OllamaModelListResponse(BaseModel):
    available: bool
    models: list[OllamaModelResponse]
    error: str | None = None


class ModelStatusResponse(BaseModel):
    provider: str
    ollama_url: str
    ollama_available: bool
    selected_model: str | None
    error: str | None = None
    gemini_available: bool = False
    gemini_model: str | None = None


class OverviewActivityResponse(BaseModel):
    id: str
    activity_type: str
    title: str
    detail: str
    occurred_at: datetime
    reference_id: str
    evidence_segment_ids: list[str]


class OverviewActionResponse(BaseModel):
    id: str
    title: str
    topic_label: str
    owner_name: str | None
    due_date: date | None
    status: str


class WorkspaceOverviewResponse(BaseModel):
    workspace_id: str
    workspace_name: str
    meeting_count: int
    active_commitment_count: int
    open_decision_count: int
    review_count: int
    recent_activity: list[OverviewActivityResponse]
    upcoming_actions: list[OverviewActionResponse]


class RecordingResponse(BaseModel):
    id: str
    meeting_id: str
    original_filename: str
    media_type: str
    size_bytes: int
    duration_ms: int
    content_sha256: str
    consent_confirmed: bool
    status: str
    retention_until: datetime | None = None


class TranscriptionRequest(BaseModel):
    provider: Literal["fixture", "faster-whisper", "gemini"] = "fixture"
    model_size: str = Field(default="tiny", min_length=1, max_length=50)
    model: str | None = Field(default=None, min_length=1, max_length=255)


class LiveTranscriptionStartRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    started_at: datetime
    timezone: str = Field(min_length=1, max_length=100)
    consent_confirmed: bool = False
    provider: Literal["gemini", "fixture", "faster-whisper"] = "gemini"
    model_size: str = Field(default="tiny", min_length=1, max_length=50)


class LiveTranscriptionSessionResponse(BaseModel):
    id: str
    workspace_id: str
    title: str
    started_at: datetime
    timezone: str
    provider: str
    model_size: str
    consent_confirmed: bool
    audio_source: Literal["microphone"]
    status: str
    recording_id: str | None = None
    transcript_id: str | None = None
    extraction_run_id: str | None = None
    extraction_status: str = "pending"
    provisional_segments: list[Segment] = Field(default_factory=list)
    finalized_segments: list[Segment] = Field(default_factory=list)


class TranscriptionResponse(BaseModel):
    recording: RecordingResponse
    transcript_id: str
    segments: list[Segment]
    extraction_run_id: str | None = None
    extraction_status: Literal["completed", "failed", "skipped"] = "skipped"


class RecordingListResponse(BaseModel):
    recordings: list[RecordingResponse]


class TranscriptCorrectionRequest(BaseModel):
    segment_id: str = Field(min_length=1)
    corrected_text: str = Field(min_length=1)
    editor: str = Field(min_length=1)


class TranscriptSpeakerCorrectionRequest(BaseModel):
    segment_id: str = Field(min_length=1)
    speaker_person_id: str = Field(min_length=1)
    editor: str = Field(min_length=1)


class WorkspacePersonResponse(BaseModel):
    id: str
    display_name: str


class TranscriptResponse(BaseModel):
    recording: RecordingResponse
    transcript_id: str
    segments: list[Segment]


class RecordingRetentionRequest(BaseModel):
    retention_until: datetime | None = None


class SegmentListResponse(BaseModel):
    meeting_id: str
    segments: list[Segment]


class SegmentSearchResult(BaseModel):
    segment_id: str
    meeting_id: str
    meeting_title: str
    speaker: str
    raw_text: str
    line_number: int
    timestamp_ms: int


class SegmentSearchResponse(BaseModel):
    query: str
    results: list[SegmentSearchResult]


class EvidenceSegmentResponse(SegmentSearchResult):
    pass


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


class ActivityGraphMeetingResponse(BaseModel):
    id: str
    title: str
    started_at: datetime
    timezone: str


class ActivityGraphPersonResponse(BaseModel):
    id: str
    name: str
    color: str


class ActivityGraphItemResponse(BaseModel):
    id: str
    statement_type: str
    title: str
    detail: str
    topic_label: str | None
    commitment_id: str | None
    review_state: str
    reason_status: str
    reason_text: str | None
    evidence: list[EvidenceLinkResponse]


class ActivityGraphCellResponse(BaseModel):
    meeting_id: str
    person_id: str
    count: int
    items: list[ActivityGraphItemResponse]


class ActivityGraphResponse(BaseModel):
    meetings: list[ActivityGraphMeetingResponse]
    people: list[ActivityGraphPersonResponse]
    cells: list[ActivityGraphCellResponse]


class CommitmentLifecycleResponse(BaseModel):
    commitment_id: str
    lifecycle_state: Literal[
        "open", "in_progress", "completed", "cancelled", "reopened", "overdue", "stale"
    ]
    projected_status: str
    owner_person_id: str | None
    due_date: str | None
    as_of: date
    overdue: bool
    stale: bool
    event_count: int
    last_event_at: datetime | None


class PersonTimelineResponse(BaseModel):
    person_id: str
    person_name: str
    events: list[TimelineEventResponse]


class TopicTimelineResponse(BaseModel):
    topic_id: str
    topic_label: str
    commitments: list[CommitmentTimelineResponse]


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1)
    provider: Literal["fixture", "ollama", "gemini"] | None = None
    model: str | None = Field(default=None, min_length=1, max_length=255)


class AnswerSentence(BaseModel):
    text: str
    evidence_segment_ids: list[str]


class QuestionResponse(BaseModel):
    answer_status: Literal["supported", "partial", "insufficient_evidence"]
    question: str
    sentences: list[AnswerSentence]
    limitations: list[str]
    query_trace_id: str


class ProposalEvidenceResponse(BaseModel):
    id: str
    segment_id: str
    meeting_id: str
    speaker: str
    raw_text: str
    line_number: int
    timestamp_ms: int
    role: str
    quoted_span: str | None


class ExtractionProposalResponse(BaseModel):
    id: str
    run_id: str
    kind: str
    actor_alias: str | None
    topic_label: str
    action: str
    due_date: date | None
    due_date_is_explicit: bool
    source_segment_ids: list[str]
    reason_status: str
    reason_text: str | None
    proposed_update_of: str | None
    model_confidence: float | None
    review_state: str
    provider: str
    model: str | None
    prompt_version: str
    evidence: list[ProposalEvidenceResponse]
    analysis: "ProposalAnalysisResponse"


class ExtractionProposalListResponse(BaseModel):
    proposals: list[ExtractionProposalResponse]


class ExtractionRunRequest(BaseModel):
    provider: Literal["fixture", "gemini"] = "fixture"
    model: str | None = Field(default=None, min_length=1, max_length=255)
    run_id: str | None = Field(default=None, min_length=1, max_length=255)
    prompt_version: str = Field(
        default="gemini-extraction-v1", min_length=1, max_length=100
    )


class ExtractionRunResponse(BaseModel):
    id: str
    workspace_id: str
    provider: str
    model: str | None
    prompt_version: str
    status: str
    proposal_count: int
    proposals: list[ExtractionProposalResponse]


class ProposalReviewRequest(BaseModel):
    action: Literal["accept", "reject", "edit"]
    actor: str = Field(min_length=1)
    candidate: dict[str, object] | None = None


class ProposalReviewResponse(BaseModel):
    proposal: ExtractionProposalResponse


class ProjectActionUpdateRequest(BaseModel):
    actor: str = Field(min_length=1)
    title: str | None = Field(default=None, min_length=1)
    topic_label: str | None = Field(default=None, min_length=1)
    owner_person_id: str | None = None
    due_date: date | None = None


class ProjectActionStatusRequest(BaseModel):
    actor: str = Field(min_length=1)
    status: Literal["open", "in_progress", "done", "cancelled"]


class ProjectActionEventResponse(BaseModel):
    id: str
    event_type: str
    actor: str
    old_value: dict[str, object]
    new_value: dict[str, object]
    sequence: int
    created_at: datetime


class ProjectActionResponse(BaseModel):
    id: str
    workspace_id: str
    source_proposal_id: str
    title: str
    topic_label: str
    owner_person_id: str | None
    owner_name: str | None
    due_date: date | None
    status: str
    source_segment_ids: list[str]
    evidence: list[ProposalEvidenceResponse]
    events: list[ProjectActionEventResponse] = Field(default_factory=list)


class ProjectActionListResponse(BaseModel):
    actions: list[ProjectActionResponse]


class ProjectActionHistoryResponse(BaseModel):
    action_id: str
    events: list[ProjectActionEventResponse]


class EntityMatchResponse(BaseModel):
    status: Literal["exact", "suggested", "ambiguous", "unmatched"]
    entity_id: str | None
    label: str | None
    reason: str


class ChangeSuggestionResponse(BaseModel):
    change_type: Literal[
        "new_commitment",
        "due_date_changed",
        "owner_changed",
        "status_changed",
        "reversal",
        "dependency",
        "no_change",
    ]
    target_id: str | None
    old_value: dict[str, object]
    new_value: dict[str, object]
    reason_status: Literal["explicit", "inferred_unconfirmed", "unknown"]
    explanation: str


class ProposalAnalysisResponse(BaseModel):
    actor: EntityMatchResponse
    topic: EntityMatchResponse
    commitment: EntityMatchResponse
    changes: list[ChangeSuggestionResponse]
