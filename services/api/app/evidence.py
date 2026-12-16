"""Workspace-scoped citation resolution for answer and search evidence."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import MeetingModel, SegmentModel, TranscriptModel


def resolve_segment(
    session: Session, *, workspace_id: str, segment_id: str
) -> dict[str, object] | None:
    """Resolve one immutable segment only when it belongs to the workspace."""

    row = session.execute(
        select(SegmentModel, MeetingModel)
        .select_from(SegmentModel)
        .join(TranscriptModel, SegmentModel.transcript_id == TranscriptModel.id)
        .join(MeetingModel, TranscriptModel.meeting_id == MeetingModel.id)
        .where(
            SegmentModel.id == segment_id,
            MeetingModel.workspace_id == workspace_id,
        )
    ).first()
    if row is None:
        return None
    segment, meeting = row
    return {
        "segment_id": segment.id,
        "meeting_id": meeting.id,
        "meeting_title": meeting.title,
        "speaker": (
            segment.speaker_person.display_name
            if segment.speaker_person
            else "Unknown"
        ),
        "raw_text": segment.raw_text,
        "line_number": segment.line_number,
        "timestamp_ms": segment.timestamp_ms,
    }


def citations_are_accessible(
    session: Session, *, workspace_id: str, segment_ids: list[str]
) -> bool:
    """Return true only when every cited segment is accessible in the workspace."""

    if not segment_ids:
        return False
    resolved = [
        resolve_segment(session, workspace_id=workspace_id, segment_id=segment_id)
        for segment_id in segment_ids
    ]
    return all(item is not None for item in resolved)
