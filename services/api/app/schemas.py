"""Schemas for the MeetFlow API and source evidence responses."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class Segment(BaseModel):
    """An immutable transcript segment with source location metadata."""

    model_config = ConfigDict(frozen=True)

    id: str
    speaker: str
    raw_text: str
    line_number: int
    timestamp_ms: int
    end_timestamp_ms: int | None = None


class Meeting(BaseModel):
    """Meeting metadata and its source segments."""

    model_config = ConfigDict(frozen=True)

    id: str
    title: str
    started_at: datetime
    timezone: str
    segments: tuple[Segment, ...]


class Workspace(BaseModel):
    """The local workspace containing the demo meeting."""

    model_config = ConfigDict(frozen=True)

    id: str
    name: str


class DemoMeetingResponse(BaseModel):
    """Response returned by the foundation demo endpoint."""

    workspace: Workspace
    meeting: Meeting
