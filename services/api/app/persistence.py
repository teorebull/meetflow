"""Persistence operations for workspace-scoped transcript imports."""

import re
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from .ingestion import ParsedTranscript
from .models import (
    MeetingModel,
    PersonModel,
    SegmentModel,
    TranscriptModel,
    WorkspaceModel,
)
from .search import rebuild_fts_index


def _person_id(workspace_id: str, display_name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", display_name.lower()).strip("-")
    return f"{workspace_id}:person:{slug or 'unknown'}"


def import_transcript(
    session: Session,
    *,
    workspace_id: str,
    workspace_name: str,
    meeting_id: str,
    title: str,
    started_at: datetime,
    timezone: str,
    transcript: ParsedTranscript,
    source_type: str = "text",
) -> tuple[MeetingModel, str]:
    """Persist a parsed transcript or return a safe duplicate result."""

    workspace = session.get(WorkspaceModel, workspace_id)
    if workspace is None:
        workspace = WorkspaceModel(id=workspace_id, name=workspace_name)
        session.add(workspace)

    meeting = session.get(MeetingModel, meeting_id)
    if meeting is not None:
        if meeting.workspace_id != workspace_id:
            raise ValueError(f"Meeting {meeting_id!r} belongs to another workspace")
        current = session.scalars(
            select(TranscriptModel)
            .where(TranscriptModel.meeting_id == meeting_id)
            .order_by(TranscriptModel.version.desc())
        ).first()
        if current is not None and current.source_hash == transcript.source_hash:
            return meeting, "duplicate"
        raise ValueError(
            f"Meeting {meeting_id!r} already exists with different transcript content"
        )

    meeting = MeetingModel(
        id=meeting_id,
        workspace_id=workspace_id,
        title=title,
        started_at=started_at,
        timezone=timezone,
    )
    transcript_model = TranscriptModel(
        id=f"{meeting_id}:transcript:v1",
        meeting_id=meeting_id,
        source_hash=transcript.source_hash,
        version=1,
        source_type=source_type,
        raw_text=transcript.source_text or transcript.normalized_text,
    )
    session.add(meeting)
    session.add(transcript_model)

    people: dict[str, PersonModel] = {}
    for parsed_segment in transcript.segments:
        person = people.get(parsed_segment.speaker)
        if person is None:
            person = session.get(
                PersonModel, _person_id(workspace_id, parsed_segment.speaker)
            )
            if person is None:
                person = PersonModel(
                    id=_person_id(workspace_id, parsed_segment.speaker),
                    workspace_id=workspace_id,
                    display_name=parsed_segment.speaker,
                )
                session.add(person)
            people[parsed_segment.speaker] = person

        session.add(
            SegmentModel(
                id=parsed_segment.id,
                transcript_id=transcript_model.id,
                speaker_person_id=person.id,
                raw_text=parsed_segment.raw_text,
                line_number=parsed_segment.line_number,
                timestamp_ms=parsed_segment.timestamp_ms,
                end_timestamp_ms=parsed_segment.end_timestamp_ms,
            )
        )

    session.flush()
    rebuild_fts_index(session)
    return meeting, "created"
