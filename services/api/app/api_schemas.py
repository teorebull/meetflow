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
