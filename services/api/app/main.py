"""FastAPI entry point for the MeetFlow local application."""

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .api_schemas import (
    CommitmentTimelineResponse,
    EvidenceLinkResponse,
    MeetingImportRequest,
    MeetingImportResponse,
    MeetingListResponse,
    MeetingSummary,
    QuestionRequest,
    QuestionResponse,
    SegmentListResponse,
    TimelineEventResponse,
)
from .db import Database, configured_database_url
from .demo_seed import seed_project_alpha
from .ingestion import ParseError, parse_transcript
from .models import (
    CommitmentModel,
    MeetingModel,
    SegmentModel,
    TranscriptModel,
)
from .persistence import import_transcript
from .questions import answer_question
from .schemas import DemoMeetingResponse, Meeting, Segment, Workspace


def get_session(request: Request):
    """Provide the application database session to a route."""

    yield from request.app.state.database.session()


def _meeting_summary(session: Session, meeting: MeetingModel) -> MeetingSummary:
    segment_count = session.scalar(
        select(func.count(SegmentModel.id))
        .join(TranscriptModel)
        .where(TranscriptModel.meeting_id == meeting.id)
    )
    return MeetingSummary(
        id=meeting.id,
        title=meeting.title,
        started_at=_display_started_at(meeting),
        timezone=meeting.timezone,
        segment_count=int(segment_count or 0),
    )


def _display_started_at(meeting: MeetingModel) -> datetime:
    """Restore the meeting-zone offset for SQLite's naive datetime values."""

    if meeting.started_at.tzinfo is not None:
        return meeting.started_at
    try:
        return meeting.started_at.replace(tzinfo=ZoneInfo(meeting.timezone))
    except ZoneInfoNotFoundError:
        return meeting.started_at


def create_app(
    database_url: str | None = None, *, seed_demo: bool | None = None
) -> FastAPI:
    """Create an application, optionally using an isolated database URL."""

    app = FastAPI(title="MeetFlow API", version="0.1.0")
    app.state.database = Database(database_url or configured_database_url())
    app.state.database.create_schema()
    if seed_demo is None:
        seed_demo = database_url is None
    if seed_demo:
        with app.state.database.session_factory() as seed_session:
            seed_project_alpha(seed_session)
            seed_session.commit()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    @app.get("/api/v1/demo/meeting", response_model=DemoMeetingResponse)
    def get_demo_meeting() -> DemoMeetingResponse:
        """Return one synthetic meeting for the foundation UI."""

        return build_demo_response()

    @app.post(
        "/api/v1/workspaces/{workspace_id}/meetings",
        response_model=MeetingImportResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def import_meeting(
        workspace_id: str,
        payload: MeetingImportRequest,
        session: Session = Depends(get_session),
    ) -> MeetingImportResponse:
        try:
            parsed = parse_transcript(payload.transcript_text, payload.meeting_id)
            meeting, import_status = import_transcript(
                session,
                workspace_id=workspace_id,
                workspace_name=payload.workspace_name or workspace_id,
                meeting_id=payload.meeting_id,
                title=payload.title,
                started_at=payload.started_at,
                timezone=payload.timezone,
                transcript=parsed,
            )
            session.commit()
        except ParseError as error:
            session.rollback()
            raise HTTPException(status_code=422, detail=str(error)) from error
        except ValueError as error:
            session.rollback()
            raise HTTPException(status_code=409, detail=str(error)) from error

        return MeetingImportResponse(
            status=import_status,
            meeting=_meeting_summary(session, meeting),
        )

    @app.get(
        "/api/v1/workspaces/{workspace_id}/meetings",
        response_model=MeetingListResponse,
    )
    def list_meetings(
        workspace_id: str, session: Session = Depends(get_session)
    ) -> MeetingListResponse:
        meetings = session.scalars(
            select(MeetingModel)
            .where(MeetingModel.workspace_id == workspace_id)
            .order_by(MeetingModel.started_at, MeetingModel.id)
        ).all()
        return MeetingListResponse(
            meetings=[_meeting_summary(session, meeting) for meeting in meetings]
        )

    @app.get(
        "/api/v1/meetings/{meeting_id}/segments",
        response_model=SegmentListResponse,
    )
    def list_segments(
        meeting_id: str, session: Session = Depends(get_session)
    ) -> SegmentListResponse:
        meeting = session.get(MeetingModel, meeting_id)
        if meeting is None:
            raise HTTPException(status_code=404, detail="Meeting not found")

        segments = session.execute(
            select(SegmentModel)
            .join(TranscriptModel)
            .where(TranscriptModel.meeting_id == meeting_id)
            .order_by(SegmentModel.line_number)
        ).scalars()
        return SegmentListResponse(
            meeting_id=meeting_id,
            segments=[
                Segment(
                    id=segment.id,
                    speaker=(
                        segment.speaker_person.display_name
                        if segment.speaker_person is not None
                        else "Unknown"
                    ),
                    raw_text=segment.raw_text,
                    line_number=segment.line_number,
                    timestamp_ms=segment.timestamp_ms,
                )
                for segment in segments
            ],
        )

    @app.get(
        "/api/v1/commitments/{commitment_id}/timeline",
        response_model=CommitmentTimelineResponse,
    )
    def get_commitment_timeline(
        commitment_id: str, session: Session = Depends(get_session)
    ) -> CommitmentTimelineResponse:
        commitment = session.get(CommitmentModel, commitment_id)
        if commitment is None:
            raise HTTPException(status_code=404, detail="Commitment not found")

        event_responses: list[TimelineEventResponse] = []
        for event in sorted(commitment.events, key=lambda item: item.sequence):
            evidence_responses = [
                EvidenceLinkResponse(
                    id=evidence_link.id,
                    segment_id=evidence_link.segment.id,
                    meeting_id=event.meeting_id,
                    speaker=(
                        evidence_link.segment.speaker_person.display_name
                        if evidence_link.segment.speaker_person is not None
                        else "Unknown"
                    ),
                    raw_text=evidence_link.segment.raw_text,
                    line_number=evidence_link.segment.line_number,
                    timestamp_ms=evidence_link.segment.timestamp_ms,
                    role=evidence_link.role,
                    quoted_span=evidence_link.quoted_span,
                )
                for evidence_link in event.evidence_links
            ]
            event_responses.append(
                TimelineEventResponse(
                    id=event.id,
                    event_type=event.event_type,
                    meeting_id=event.meeting_id,
                    actor_id=event.actor_id,
                    actor_name=event.actor.display_name if event.actor else None,
                    old_value=json.loads(event.old_json),
                    new_value=json.loads(event.new_json),
                    reason_status=event.reason_status,
                    reason_text=event.reason_text,
                    review_state=event.review_state,
                    sequence=event.sequence,
                    evidence=evidence_responses,
                )
            )

        return CommitmentTimelineResponse(
            commitment_id=commitment.id,
            topic_id=commitment.topic_id,
            topic_label=commitment.topic.label,
            action=commitment.action,
            current_owner_id=commitment.current_owner_person_id,
            current_owner_name=(
                commitment.owner.display_name if commitment.owner else None
            ),
            current_due_date=commitment.current_due_date,
            current_status=commitment.current_status,
            events=event_responses,
        )

    @app.post(
        "/api/v1/workspaces/{workspace_id}/questions",
        response_model=QuestionResponse,
    )
    def ask_question(
        workspace_id: str,
        payload: QuestionRequest,
        session: Session = Depends(get_session),
    ) -> QuestionResponse:
        return answer_question(
            session, workspace_id=workspace_id, question=payload.question
        )

    return app


def build_demo_response() -> DemoMeetingResponse:
    """Build deterministic synthetic data without persistence or network calls."""

    fixture_path = (
        Path(__file__).resolve().parents[3]
        / "data"
        / "fixtures"
        / "project_alpha"
        / "alpha-m1.txt"
    )
    transcript = parse_transcript(
        fixture_path.read_text(encoding="utf-8"), meeting_id="alpha-m1"
    )

    return DemoMeetingResponse(
        workspace=Workspace(id="project-alpha", name="Project Alpha"),
        meeting=Meeting(
            id="alpha-m1",
            title="Sprint Planning",
            started_at=datetime.fromisoformat("2026-12-01T10:00:00+01:00"),
            timezone="Europe/Madrid",
            segments=tuple(
                Segment(
                    id=segment.id,
                    speaker=segment.speaker,
                    raw_text=segment.raw_text,
                    line_number=segment.line_number,
                    timestamp_ms=segment.timestamp_ms,
                )
                for segment in transcript.segments
            ),
        ),
    )


app = create_app()
