"""FastAPI entry point for the MeetFlow local application."""

import hashlib
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    Query,
    Request,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from sqlalchemy import delete as sqlalchemy_delete
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .activity_graph import build_activity_graph
from .api_schemas import (
    ActivityGraphResponse,
    CommitmentLifecycleResponse,
    CommitmentTimelineResponse,
    EvidenceLinkResponse,
    EvidenceSegmentResponse,
    ExtractionProposalListResponse,
    ExtractionProposalResponse,
    ExtractionRunRequest,
    ExtractionRunResponse,
    HealthResponse,
    LiveTranscriptionSessionResponse,
    LiveTranscriptionStartRequest,
    MeetingImportRequest,
    MeetingImportResponse,
    MeetingListResponse,
    MeetingSummary,
    ModelStatusResponse,
    OllamaModelListResponse,
    OllamaModelResponse,
    OverviewActionResponse,
    OverviewActivityResponse,
    PersonTimelineResponse,
    ProjectActionEventResponse,
    ProjectActionHistoryResponse,
    ProjectActionListResponse,
    ProjectActionResponse,
    ProjectActionStatusRequest,
    ProjectActionUpdateRequest,
    ProposalEvidenceResponse,
    ProposalReviewRequest,
    ProposalReviewResponse,
    QuestionRequest,
    QuestionResponse,
    RecordingListResponse,
    RecordingResponse,
    RecordingRetentionRequest,
    SegmentListResponse,
    SegmentSearchResponse,
    SegmentSearchResult,
    TimelineEventResponse,
    TopicTimelineResponse,
    TranscriptCorrectionRequest,
    TranscriptionRequest,
    TranscriptionResponse,
    TranscriptResponse,
    TranscriptSpeakerCorrectionRequest,
    WorkspaceOverviewResponse,
    WorkspacePersonResponse,
)
from .audio import (
    AudioValidationError,
    FasterWhisperLiveTranscriptionProvider,
    FasterWhisperTranscriptionProvider,
    FixtureLiveTranscriptionProvider,
    FixtureTranscriptionProvider,
    PrecomputedTranscriptionProvider,
    TranscriptionError,
    recording_duration_ms,
    save_recording,
    transcribe_recording,
)
from .commitment_lifecycle import get_commitment_lifecycle
from .db import Database, configured_database_url
from .demo_seed import seed_fixture_extraction, seed_project_alpha
from .evidence import citations_are_accessible, resolve_segment
from .extraction import (
    ExtractionCandidate,
    ExtractionValidationError,
    FixtureExtractionProvider,
)
from .extraction_persistence import (
    build_workspace_evidence_bundle,
    create_extraction_run,
    review_proposal,
)
from .gemini import (
    GeminiClient,
    GeminiError,
    configured_gemini_api_key,
    configured_gemini_model,
    configured_gemini_transcription_model,
    remote_inference_allowed,
)
from .gemini_extraction import EXTRACTION_PROMPT_VERSION, GeminiExtractionProvider
from .ingestion import (
    ParseError,
    TeamsVttParseError,
    normalized_to_parsed_transcript,
    parse_teams_vtt,
    parse_transcript,
)
from .live_transcription import (
    LiveTranscriptionSession,
    finalize_live_transcription,
    session_payload,
)
from .matching import analyze_proposal
from .models import (
    CommitmentEventModel,
    CommitmentModel,
    ExtractionProposalModel,
    ExtractionRunModel,
    MeetingModel,
    PersonModel,
    ProjectActionEventModel,
    ProjectActionModel,
    RecordingModel,
    SegmentModel,
    TopicModel,
    TranscriptCorrectionModel,
    TranscriptModel,
    WorkspaceModel,
)
from .ollama import (
    OllamaClient,
    OllamaError,
    configured_model_provider,
    configured_ollama_model,
    configured_ollama_url,
)
from .persistence import import_transcript
from .project_actions import ACTION_STATUSES, transition_action, update_action
from .questions import (
    answer_question,
    answer_question_with_model,
    answer_question_with_ollama,
)
from .schemas import DemoMeetingResponse, Meeting, Segment, Workspace
from .search import rebuild_fts_index, search_segments
from .workspace_export import build_workspace_export, render_workspace_markdown


def get_session(request: Request):
    """Provide the application database session to a route."""

    yield from request.app.state.database.session()


def _run_automatic_extraction(
    session: Session,
    *,
    workspace_id: str,
    meeting_id: str,
    transcription_provider: str,
) -> ExtractionRunModel:
    """Extract only the newly transcribed meeting into reviewable proposals."""

    if transcription_provider == "gemini":
        model = configured_gemini_model()
        provider = GeminiExtractionProvider(GeminiClient(), model=model)
    else:
        model = None
        provider = FixtureExtractionProvider()
    bundle = build_workspace_evidence_bundle(
        session, workspace_id, meeting_id=meeting_id
    )
    evidence_fingerprint = "|".join(
        f"{segment.id}:{segment.speaker}:{segment.raw_text}"
        for segment in bundle.segments
    )
    run_id = "automatic-extraction-" + hashlib.sha256(
        f"{workspace_id}:{meeting_id}:{transcription_provider}:{model}:"
        f"{EXTRACTION_PROMPT_VERSION}:{evidence_fingerprint}".encode("utf-8")
    ).hexdigest()[:20]
    run = create_extraction_run(
        session,
        workspace_id=workspace_id,
        provider=provider,
        run_id=run_id,
        provider_name=transcription_provider,
        model=model,
        prompt_version=EXTRACTION_PROMPT_VERSION,
        meeting_id=meeting_id,
    )
    session.commit()
    return run


def _workspace_overview(
    session: Session, workspace: WorkspaceModel
) -> WorkspaceOverviewResponse:
    meeting_count = int(
        session.scalar(
            select(func.count(MeetingModel.id)).where(
                MeetingModel.workspace_id == workspace.id
            )
        )
        or 0
    )
    active_commitment_count = int(
        session.scalar(
            select(func.count(CommitmentModel.id)).where(
                CommitmentModel.workspace_id == workspace.id,
                CommitmentModel.current_status.notin_(
                    ["done", "completed", "cancelled"]
                ),
            )
        )
        or 0
    )
    open_decision_count = int(
        session.scalar(
            select(func.count(ProjectActionModel.id))
            .join(
                ExtractionProposalModel,
                ProjectActionModel.source_proposal_id == ExtractionProposalModel.id,
            )
            .where(
                ProjectActionModel.workspace_id == workspace.id,
                ProjectActionModel.status.in_(["open", "in_progress"]),
                ExtractionProposalModel.kind == "decision",
            )
        )
        or 0
    )
    review_count = int(
        session.scalar(
            select(func.count(ExtractionProposalModel.id)).where(
                ExtractionProposalModel.workspace_id == workspace.id,
                ExtractionProposalModel.review_state.in_(["proposed", "needs_review"]),
            )
        )
        or 0
    )

    activity: list[tuple[datetime, OverviewActivityResponse]] = []
    commitment_rows = session.execute(
        select(CommitmentEventModel, CommitmentModel, MeetingModel)
        .join(CommitmentModel, CommitmentEventModel.commitment_id == CommitmentModel.id)
        .join(MeetingModel, CommitmentEventModel.meeting_id == MeetingModel.id)
        .where(
            CommitmentModel.workspace_id == workspace.id,
            CommitmentEventModel.review_state == "accepted",
        )
    ).all()
    for event, commitment, meeting in commitment_rows:
        occurred_at = _display_started_at(meeting)
        activity.append(
            (
                occurred_at,
                OverviewActivityResponse(
                    id=f"commitment:{event.id}",
                    activity_type="commitment_event",
                    title=event.event_type.replace("_", " ").title(),
                    detail=commitment.action,
                    occurred_at=occurred_at,
                    reference_id=commitment.id,
                    evidence_segment_ids=[
                        evidence.segment_id for evidence in event.evidence_links
                    ],
                ),
            )
        )

    action_rows = session.execute(
        select(ProjectActionEventModel, ProjectActionModel)
        .join(
            ProjectActionModel,
            ProjectActionEventModel.action_id == ProjectActionModel.id,
        )
        .where(ProjectActionModel.workspace_id == workspace.id)
    ).all()
    for event, action in action_rows:
        occurred_at = event.created_at
        if occurred_at.tzinfo is None:
            occurred_at = occurred_at.replace(tzinfo=timezone.utc)
        activity.append(
            (
                occurred_at,
                OverviewActivityResponse(
                    id=f"action:{event.id}",
                    activity_type="project_action",
                    title=event.event_type.replace("_", " ").title(),
                    detail=action.title,
                    occurred_at=occurred_at,
                    reference_id=action.id,
                    evidence_segment_ids=[
                        link.segment_id
                        for link in action.source_proposal.evidence_links
                    ],
                ),
            )
        )

    upcoming_rows = session.scalars(
        select(ProjectActionModel)
        .where(
            ProjectActionModel.workspace_id == workspace.id,
            ProjectActionModel.status.in_(["open", "in_progress"]),
        )
    ).all()
    upcoming_rows.sort(
        key=lambda action: (
            action.due_date is None,
            action.due_date or "",
            action.created_at,
        )
    )

    return WorkspaceOverviewResponse(
        workspace_id=workspace.id,
        workspace_name=workspace.name,
        meeting_count=meeting_count,
        active_commitment_count=active_commitment_count,
        open_decision_count=open_decision_count,
        review_count=review_count,
        recent_activity=[
            item
            for _occurred_at, item in sorted(
                activity, key=lambda row: row[0], reverse=True
            )[:8]
        ],
        upcoming_actions=[
            OverviewActionResponse(
                id=action.id,
                title=action.title,
                topic_label=action.topic_label,
                owner_name=action.owner.display_name if action.owner else None,
                due_date=(
                    date.fromisoformat(action.due_date) if action.due_date else None
                ),
                status=action.status,
            )
            for action in upcoming_rows[:6]
        ],
    )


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
    database_url: str | None = None,
    *,
    seed_demo: bool | None = None,
    recording_dir: str | Path | None = None,
) -> FastAPI:
    """Create an application, optionally using an isolated database URL."""

    app = FastAPI(title="MeetFlow API", version="0.1.0")
    app.state.database = Database(database_url or configured_database_url())
    app.state.recording_dir = Path(
        recording_dir or os.getenv("MEETFLOW_RECORDINGS_DIR", "data/recordings")
    )
    app.state.live_sessions: dict[str, LiveTranscriptionSession] = {}
    app.state.database.create_schema()
    if seed_demo is None:
        seed_demo = database_url is None
    if seed_demo:
        with app.state.database.session_factory() as seed_session:
            seed_project_alpha(seed_session)
            seed_fixture_extraction(seed_session)
            seed_session.commit()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(status="ok", service="meetflow-api", version="0.1.0")

    @app.get("/api/v1/models/ollama", response_model=OllamaModelListResponse)
    def list_ollama_models() -> OllamaModelListResponse:
        try:
            models = OllamaClient().list_models()
        except OllamaError as error:
            return OllamaModelListResponse(available=False, models=[], error=str(error))
        return OllamaModelListResponse(
            available=True,
            models=[
                OllamaModelResponse.model_validate(model, from_attributes=True)
                for model in models
            ],
        )

    @app.get("/api/v1/models/gemini", response_model=OllamaModelListResponse)
    def list_gemini_models() -> OllamaModelListResponse:
        try:
            models = GeminiClient().list_models()
        except GeminiError as error:
            return OllamaModelListResponse(available=False, models=[], error=str(error))
        return OllamaModelListResponse(
            available=True,
            models=[OllamaModelResponse(name=model.name) for model in models],
        )

    @app.get("/api/v1/models/status", response_model=ModelStatusResponse)
    def model_status() -> ModelStatusResponse:
        provider = configured_model_provider()
        gemini_ready = bool(configured_gemini_api_key()) and remote_inference_allowed()
        gemini_error = None
        if not configured_gemini_api_key():
            gemini_error = "GOOGLE_API_KEY is not configured"
        elif not remote_inference_allowed():
            gemini_error = (
                "Remote inference is disabled; set MEETFLOW_ALLOW_REMOTE_INFERENCE=true"
            )
        ollama_error: str | None = None
        try:
            models = OllamaClient().list_models()
        except OllamaError as error:
            models = []
            ollama_error = str(error)
        return ModelStatusResponse(
            provider=provider,
            ollama_url=configured_ollama_url(),
            ollama_available=not ollama_error,
            selected_model=(
                configured_gemini_model()
                if provider == "gemini"
                else configured_ollama_model() or (models[0].name if models else None)
            ),
            error=(
                gemini_error
                if provider == "gemini" and not gemini_ready
                else ollama_error if provider == "ollama" else None
            ),
            gemini_available=gemini_ready,
            gemini_model=configured_gemini_model(),
        )

    @app.get(
        "/api/v1/workspaces/{workspace_id}/overview",
        response_model=WorkspaceOverviewResponse,
    )
    def workspace_overview(
        workspace_id: str, session: Session = Depends(get_session)
    ) -> WorkspaceOverviewResponse:
        workspace = session.get(WorkspaceModel, workspace_id)
        if workspace is None:
            raise HTTPException(status_code=404, detail="Workspace not found")
        return _workspace_overview(session, workspace)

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
            if payload.source_format == "teams_vtt":
                parsed = normalized_to_parsed_transcript(
                    parse_teams_vtt(payload.transcript_text, payload.meeting_id)
                )
            else:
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
                source_type=(
                    "microsoft_teams_vtt"
                    if payload.source_format == "teams_vtt"
                    else "text"
                ),
            )
            session.commit()
            if payload.source_format == "teams_vtt":
                try:
                    _run_automatic_extraction(
                        session,
                        workspace_id=workspace_id,
                        meeting_id=payload.meeting_id,
                        transcription_provider=(
                            "gemini"
                            if configured_model_provider() == "gemini"
                            else "fixture"
                        ),
                    )
                except Exception:
                    session.rollback()
        except (ParseError, TeamsVttParseError) as error:
            session.rollback()
            raise HTTPException(status_code=422, detail=str(error)) from error
        except ValueError as error:
            session.rollback()
            raise HTTPException(status_code=409, detail=str(error)) from error

        return MeetingImportResponse(
            status=import_status,
            meeting=_meeting_summary(session, meeting),
        )

    @app.post(
        "/api/v1/workspaces/{workspace_id}/recordings",
        response_model=RecordingResponse,
        status_code=status.HTTP_201_CREATED,
    )
    async def import_recording(
        workspace_id: str,
        request: Request,
        meeting_id: str = Query(min_length=1),
        title: str = Query(min_length=1),
        started_at: datetime = Query(),
        timezone: str = Query(min_length=1),
        duration_ms: int | None = Query(default=None, ge=1),
        consent_confirmed: bool = Query(default=False),
        session: Session = Depends(get_session),
    ) -> RecordingResponse:
        media_type = request.headers.get("content-type", "").split(";", 1)[0]
        filename = request.headers.get("x-filename", "recording.audio")
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > 100 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Recording is too large")
        data = await request.body()
        detected_duration = recording_duration_ms(data, media_type)
        resolved_duration = detected_duration or duration_ms
        if resolved_duration is None:
            raise HTTPException(
                status_code=422,
                detail="duration_ms is required for non-WAV audio",
            )
        try:
            recording = save_recording(
                session,
                recording_dir=request.app.state.recording_dir,
                workspace_id=workspace_id,
                workspace_name=workspace_id,
                meeting_id=meeting_id,
                title=title,
                started_at=started_at,
                timezone=timezone,
                filename=filename,
                media_type=media_type,
                data=data,
                duration_ms=resolved_duration,
                consent_confirmed=consent_confirmed,
            )
            session.commit()
        except AudioValidationError as error:
            session.rollback()
            raise HTTPException(status_code=422, detail=str(error)) from error
        return _recording_response(recording)

    @app.post(
        "/api/v1/workspaces/{workspace_id}/live-transcriptions",
        response_model=LiveTranscriptionSessionResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def start_live_transcription(
        workspace_id: str,
        payload: LiveTranscriptionStartRequest,
        request: Request,
        session: Session = Depends(get_session),
    ) -> LiveTranscriptionSessionResponse:
        if session.get(WorkspaceModel, workspace_id) is None:
            raise HTTPException(status_code=404, detail="Workspace not found")
        if not payload.consent_confirmed:
            raise HTTPException(
                status_code=422, detail="Explicit microphone consent is required"
            )
        live_session = LiveTranscriptionSession(
            id=f"live-{uuid4().hex[:20]}",
            workspace_id=workspace_id,
            title=payload.title,
            started_at=payload.started_at,
            timezone=payload.timezone,
            provider=payload.provider,
            model_size=payload.model_size,
            consent_confirmed=True,
            meeting_id=f"live-meeting-{uuid4().hex[:20]}",
            temp_path=str(
                app.state.recording_dir / ".live" / f"{uuid4().hex[:20]}.webm"
            ),
        )
        request.app.state.live_sessions[live_session.id] = live_session
        return LiveTranscriptionSessionResponse.model_validate(
            session_payload(live_session)
        )

    @app.get(
        "/api/v1/workspaces/{workspace_id}/live-transcriptions/{session_id}",
        response_model=LiveTranscriptionSessionResponse,
    )
    def get_live_transcription(
        workspace_id: str,
        session_id: str,
        request: Request,
    ) -> LiveTranscriptionSessionResponse:
        live_session = request.app.state.live_sessions.get(session_id)
        if live_session is None or live_session.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Live session not found")
        return LiveTranscriptionSessionResponse.model_validate(
            session_payload(live_session)
        )

    @app.websocket(
        "/api/v1/workspaces/{workspace_id}/live-transcriptions/{session_id}/stream"
    )
    async def stream_live_transcription(
        websocket: WebSocket,
        workspace_id: str,
        session_id: str,
    ) -> None:
        live_session = websocket.app.state.live_sessions.get(session_id)
        if live_session is None or live_session.workspace_id != workspace_id:
            await websocket.close(code=1008, reason="Live session not found")
            return
        await websocket.accept()
        providers = {
            "fixture": FixtureLiveTranscriptionProvider(),
            "faster-whisper": FasterWhisperLiveTranscriptionProvider(),
        }
        provider = providers.get(
            live_session.provider, FixtureLiveTranscriptionProvider()
        )
        expecting_final_audio = False
        try:
            while True:
                message = await websocket.receive()
                if message.get("type") == "websocket.disconnect":
                    live_session.status = "interrupted"
                    return
                if message.get("text") is not None:
                    command = json.loads(message["text"])
                    if command.get("type") == "configure":
                        live_session.media_type = str(
                            command.get("media_type") or live_session.media_type
                        )
                    elif command.get("type") == "final_audio":
                        live_session.media_type = str(
                            command.get("media_type") or live_session.media_type
                        )
                        expecting_final_audio = True
                        continue
                    elif command.get("type") == "pause":
                        live_session.status = "paused"
                    elif command.get("type") == "resume":
                        live_session.status = "recording"
                    elif command.get("type") == "stop":
                        live_session.status = "stopped"
                        with (
                            websocket.app.state.database.session_factory()
                            as db_session
                        ):
                            finalize_live_transcription(
                                db_session,
                                live_session=live_session,
                                recording_dir=websocket.app.state.recording_dir,
                            )
                            db_session.commit()
                            try:
                                extraction_run = _run_automatic_extraction(
                                    db_session,
                                    workspace_id=live_session.workspace_id,
                                    meeting_id=live_session.meeting_id,
                                    transcription_provider=live_session.provider,
                                )
                                live_session.extraction_run_id = extraction_run.id
                                live_session.extraction_status = "completed"
                            except Exception:
                                db_session.rollback()
                                live_session.extraction_status = "failed"
                        await websocket.send_json(session_payload(live_session))
                        await websocket.close(code=1000)
                        return
                    await websocket.send_json(session_payload(live_session))
                    continue
                chunk = message.get("bytes")
                if not chunk:
                    continue
                if expecting_final_audio:
                    live_session.final_audio_data = chunk
                    expecting_final_audio = False
                    continue
                if live_session.status != "recording":
                    continue
                live_session.chunks.append(chunk)
                if live_session.temp_path:
                    temporary_path = Path(live_session.temp_path)
                    temporary_path.parent.mkdir(parents=True, exist_ok=True)
                    with temporary_path.open("ab") as temporary_file:
                        temporary_file.write(chunk)
                segments = provider.transcribe_chunk(
                    chunk,
                    media_type=live_session.media_type,
                    offset_ms=live_session.offset_ms,
                    model_size=live_session.model_size,
                )
                live_session.provisional_segments.extend(segments)
                if segments:
                    live_session.offset_ms = max(
                        live_session.offset_ms,
                        max(segment.end_ms for segment in segments),
                    )
                await websocket.send_json(session_payload(live_session))
        except WebSocketDisconnect:
            live_session.status = "interrupted"
        except Exception as error:
            live_session.status = "error"
            await websocket.send_json({"status": "error", "detail": str(error)})
            await websocket.close(code=1011)

    @app.post(
        "/api/v1/workspaces/{workspace_id}/live-transcriptions/{session_id}/finalize",
        response_model=LiveTranscriptionSessionResponse,
    )
    def finalize_live_transcription_session(
        workspace_id: str,
        session_id: str,
        request: Request,
    ) -> LiveTranscriptionSessionResponse:
        live_session = request.app.state.live_sessions.get(session_id)
        if live_session is None or live_session.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Live session not found")
        try:
            with request.app.state.database.session_factory() as db_session:
                finalize_live_transcription(
                    db_session,
                    live_session=live_session,
                    recording_dir=request.app.state.recording_dir,
                )
                db_session.commit()
        except (AudioValidationError, TranscriptionError, ValueError) as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        return LiveTranscriptionSessionResponse.model_validate(
            session_payload(live_session)
        )

    @app.post(
        "/api/v1/workspaces/{workspace_id}/recordings/{recording_id}/transcribe",
        response_model=TranscriptionResponse,
    )
    def transcribe_audio(
        workspace_id: str,
        recording_id: str,
        payload: TranscriptionRequest,
        session: Session = Depends(get_session),
    ) -> TranscriptionResponse:
        recording = session.get(RecordingModel, recording_id)
        if recording is None or recording.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Recording not found")
        provider = (
            FixtureTranscriptionProvider()
            if payload.provider == "fixture"
            else FasterWhisperTranscriptionProvider()
        )
        try:
            if payload.provider == "gemini":
                gemini = GeminiClient()
                segments = gemini.transcribe_audio(
                    Path(recording.storage_path),
                    media_type=recording.media_type,
                    model=payload.model or configured_gemini_transcription_model(),
                )
                provider = PrecomputedTranscriptionProvider(segments)
            transcript = transcribe_recording(
                session,
                recording=recording,
                provider=provider,
                model_size=payload.model_size,
            )
            session.commit()
        except (TranscriptionError, GeminiError) as error:
            session.rollback()
            raise HTTPException(status_code=422, detail=str(error)) from error
        extraction_run_id: str | None = None
        extraction_status = "skipped"
        try:
            extraction_run = _run_automatic_extraction(
                session,
                workspace_id=workspace_id,
                meeting_id=recording.meeting_id,
                transcription_provider=payload.provider,
            )
            extraction_run_id = extraction_run.id
            extraction_status = "completed"
        except Exception:
            session.rollback()
            extraction_status = "failed"
        return TranscriptionResponse(
            recording=_recording_response(recording),
            transcript_id=transcript.id,
            segments=_transcript_segments(session, recording.id, transcript),
            extraction_run_id=extraction_run_id,
            extraction_status=extraction_status,
        )

    @app.get(
        "/api/v1/workspaces/{workspace_id}/recordings",
        response_model=RecordingListResponse,
    )
    def list_recordings(
        workspace_id: str, session: Session = Depends(get_session)
    ) -> RecordingListResponse:
        recordings = session.scalars(
            select(RecordingModel)
            .where(RecordingModel.workspace_id == workspace_id)
            .order_by(RecordingModel.created_at, RecordingModel.id)
        ).all()
        return RecordingListResponse(
            recordings=[_recording_response(recording) for recording in recordings]
        )

    @app.post(
        "/api/v1/workspaces/{workspace_id}/recordings/{recording_id}/retention",
        response_model=RecordingResponse,
    )
    def set_recording_retention(
        workspace_id: str,
        recording_id: str,
        payload: RecordingRetentionRequest,
        session: Session = Depends(get_session),
    ) -> RecordingResponse:
        recording = session.get(RecordingModel, recording_id)
        if recording is None or recording.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Recording not found")
        recording.retention_until = payload.retention_until
        session.commit()
        return _recording_response(recording)

    @app.delete(
        "/api/v1/workspaces/{workspace_id}/recordings/{recording_id}",
        status_code=status.HTTP_204_NO_CONTENT,
    )
    def delete_recording(
        workspace_id: str,
        recording_id: str,
        confirm: bool = Query(default=False),
        session: Session = Depends(get_session),
    ) -> Response:
        recording = session.get(RecordingModel, recording_id)
        if recording is None or recording.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Recording not found")
        if not confirm:
            raise HTTPException(
                status_code=400,
                detail="Explicit confirm=true is required to delete a recording",
            )
        audio_path = Path(recording.storage_path)
        transcript_ids = session.scalars(
            select(TranscriptModel.id).where(
                TranscriptModel.meeting_id == recording.meeting_id,
                TranscriptModel.source_type == "audio",
            )
        ).all()
        if transcript_ids:
            session.execute(
                sqlalchemy_delete(TranscriptCorrectionModel).where(
                    TranscriptCorrectionModel.recording_id == recording_id
                )
            )
            session.execute(
                sqlalchemy_delete(SegmentModel).where(
                    SegmentModel.transcript_id.in_(transcript_ids)
                )
            )
            session.execute(
                sqlalchemy_delete(TranscriptModel).where(
                    TranscriptModel.id.in_(transcript_ids)
                )
            )
        session.delete(recording)
        session.commit()
        rebuild_fts_index(session)
        session.commit()
        audio_path.unlink(missing_ok=True)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.get(
        "/api/v1/workspaces/{workspace_id}/recordings/{recording_id}/audio"
    )
    def serve_recording_audio(
        workspace_id: str,
        recording_id: str,
        session: Session = Depends(get_session),
    ) -> FileResponse:
        recording = session.get(RecordingModel, recording_id)
        if recording is None or recording.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Recording not found")
        path = Path(recording.storage_path)
        if not path.is_file():
            raise HTTPException(status_code=404, detail="Recording file not found")
        return FileResponse(path, media_type=recording.media_type)

    @app.get(
        "/api/v1/workspaces/{workspace_id}/recordings/{recording_id}/transcript",
        response_model=TranscriptResponse,
    )
    def get_recording_transcript(
        workspace_id: str,
        recording_id: str,
        session: Session = Depends(get_session),
    ) -> TranscriptResponse:
        recording = session.get(RecordingModel, recording_id)
        if recording is None or recording.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Recording not found")
        transcript = _recording_transcript(session, recording)
        if transcript is None:
            raise HTTPException(status_code=404, detail="Transcript not found")
        return TranscriptResponse(
            recording=_recording_response(recording),
            transcript_id=transcript.id,
            segments=_transcript_segments(session, recording.id, transcript),
        )

    @app.get(
        "/api/v1/workspaces/{workspace_id}/people",
        response_model=list[WorkspacePersonResponse],
    )
    def list_workspace_people(
        workspace_id: str,
        session: Session = Depends(get_session),
    ) -> list[WorkspacePersonResponse]:
        people = session.scalars(
            select(PersonModel)
            .where(PersonModel.workspace_id == workspace_id)
            .order_by(PersonModel.display_name)
        ).all()
        return [
            WorkspacePersonResponse(id=person.id, display_name=person.display_name)
            for person in people
        ]

    @app.post(
        "/api/v1/workspaces/{workspace_id}/recordings/{recording_id}/transcript/corrections",
        response_model=TranscriptResponse,
    )
    def correct_transcript_segment(
        workspace_id: str,
        recording_id: str,
        payload: TranscriptCorrectionRequest,
        session: Session = Depends(get_session),
    ) -> TranscriptResponse:
        recording = session.get(RecordingModel, recording_id)
        if recording is None or recording.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Recording not found")
        transcript = _recording_transcript(session, recording)
        segment = session.get(SegmentModel, payload.segment_id)
        if (
            transcript is None
            or segment is None
            or segment.transcript_id != transcript.id
        ):
            raise HTTPException(status_code=404, detail="Transcript segment not found")
        existing_count = session.scalar(
            select(func.count(TranscriptCorrectionModel.id)).where(
                TranscriptCorrectionModel.recording_id == recording_id
            )
        )
        session.add(
            TranscriptCorrectionModel(
                id=f"correction-{recording_id}-{int(existing_count or 0) + 1}",
                recording_id=recording_id,
                segment_id=segment.id,
                original_text=segment.raw_text,
                corrected_text=payload.corrected_text,
                editor=payload.editor,
                created_at=datetime.now().astimezone(),
            )
        )
        session.commit()
        return TranscriptResponse(
            recording=_recording_response(recording),
            transcript_id=transcript.id,
            segments=_transcript_segments(session, recording.id, transcript),
        )

    @app.post(
        "/api/v1/workspaces/{workspace_id}/recordings/{recording_id}"
        "/transcript/speaker-corrections",
        response_model=TranscriptResponse,
    )
    def correct_transcript_speaker(
        workspace_id: str,
        recording_id: str,
        payload: TranscriptSpeakerCorrectionRequest,
        session: Session = Depends(get_session),
    ) -> TranscriptResponse:
        recording = session.get(RecordingModel, recording_id)
        person = session.get(PersonModel, payload.speaker_person_id)
        transcript = _recording_transcript(session, recording) if recording else None
        segment = session.get(SegmentModel, payload.segment_id)
        if (
            recording is None
            or recording.workspace_id != workspace_id
            or person is None
            or person.workspace_id != workspace_id
            or transcript is None
            or segment is None
            or segment.transcript_id != transcript.id
        ):
            raise HTTPException(
                status_code=404, detail="Transcript speaker target not found"
            )
        existing_count = session.scalar(
            select(func.count(TranscriptCorrectionModel.id)).where(
                TranscriptCorrectionModel.recording_id == recording_id
            )
        )
        session.add(
            TranscriptCorrectionModel(
                id=f"correction-{recording_id}-{int(existing_count or 0) + 1}",
                recording_id=recording_id,
                segment_id=segment.id,
                original_text=segment.raw_text,
                corrected_text=segment.raw_text,
                corrected_speaker_person_id=person.id,
                editor=payload.editor,
                created_at=datetime.now().astimezone(),
            )
        )
        session.commit()
        return TranscriptResponse(
            recording=_recording_response(recording),
            transcript_id=transcript.id,
            segments=_transcript_segments(session, recording.id, transcript),
        )

    @app.post(
        "/api/v1/workspaces/{workspace_id}/recordings/{recording_id}"
        "/transcript/re-extract",
        response_model=ExtractionRunResponse,
    )
    def reextract_recording_transcript(
        workspace_id: str,
        recording_id: str,
        payload: ExtractionRunRequest,
        session: Session = Depends(get_session),
    ) -> ExtractionRunResponse:
        recording = session.get(RecordingModel, recording_id)
        if recording is None or recording.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Recording not found")
        try:
            run = _run_automatic_extraction(
                session,
                workspace_id=workspace_id,
                meeting_id=recording.meeting_id,
                transcription_provider=payload.provider,
            )
        except (GeminiError, ExtractionValidationError, ValueError) as error:
            session.rollback()
            raise HTTPException(status_code=422, detail=str(error)) from error
        proposals = session.scalars(
            select(ExtractionProposalModel)
            .where(ExtractionProposalModel.run_id == run.id)
            .order_by(ExtractionProposalModel.created_at, ExtractionProposalModel.id)
        ).all()
        return ExtractionRunResponse(
            id=run.id,
            workspace_id=run.workspace_id,
            provider=run.provider,
            model=run.model,
            prompt_version=run.prompt_version,
            status=run.status,
            proposal_count=len(proposals),
            proposals=[_proposal_response(session, proposal) for proposal in proposals],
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
                    end_timestamp_ms=segment.end_timestamp_ms,
                )
                for segment in segments
            ],
        )

    @app.get(
        "/api/v1/workspaces/{workspace_id}/search/segments",
        response_model=SegmentSearchResponse,
    )
    def search_transcript_segments(
        workspace_id: str,
        q: str = Query(min_length=1),
        limit: int = Query(default=20, ge=1, le=100),
        session: Session = Depends(get_session),
    ) -> SegmentSearchResponse:
        return SegmentSearchResponse(
            query=q,
            results=[
                SegmentSearchResult.model_validate(result)
                for result in search_segments(
                    session, workspace_id=workspace_id, query=q, limit=limit
                )
            ],
        )

    @app.get(
        "/api/v1/workspaces/{workspace_id}/activity-graph",
        response_model=ActivityGraphResponse,
    )
    def get_activity_graph(
        workspace_id: str,
        session: Session = Depends(get_session),
    ) -> ActivityGraphResponse:
        if session.get(WorkspaceModel, workspace_id) is None:
            raise HTTPException(status_code=404, detail="Workspace not found")
        return build_activity_graph(session, workspace_id)

    @app.get("/api/v1/workspaces/{workspace_id}/export")
    def export_workspace(
        workspace_id: str,
        format: str = Query(default="json"),
        session: Session = Depends(get_session),
    ) -> Response:
        if format not in {"json", "markdown"}:
            raise HTTPException(
                status_code=422, detail="Format must be json or markdown"
            )
        workspace = session.get(WorkspaceModel, workspace_id)
        if workspace is None:
            raise HTTPException(status_code=404, detail="Workspace not found")
        payload = build_workspace_export(session, workspace)
        if format == "markdown":
            return Response(
                content=render_workspace_markdown(payload),
                media_type="text/markdown",
                headers={
                    "Content-Disposition": (
                        f'attachment; filename="meetflow-{workspace_id}.md"'
                    )
                },
            )
        return Response(
            content=json.dumps(payload, indent=2, ensure_ascii=False),
            media_type="application/json",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="meetflow-{workspace_id}.json"'
                )
            },
        )

    @app.get(
        "/api/v1/workspaces/{workspace_id}/evidence/{segment_id}",
        response_model=EvidenceSegmentResponse,
    )
    def resolve_evidence_segment(
        workspace_id: str,
        segment_id: str,
        session: Session = Depends(get_session),
    ) -> EvidenceSegmentResponse:
        evidence = resolve_segment(
            session, workspace_id=workspace_id, segment_id=segment_id
        )
        if evidence is None:
            raise HTTPException(status_code=404, detail="Evidence segment not found")
        return EvidenceSegmentResponse.model_validate(evidence)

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

        return _commitment_timeline_response(commitment)

    @app.get(
        "/api/v1/workspaces/{workspace_id}/commitments/{commitment_id}/lifecycle",
        response_model=CommitmentLifecycleResponse,
    )
    def get_commitment_lifecycle_status(
        workspace_id: str,
        commitment_id: str,
        as_of: date | None = Query(default=None),
        session: Session = Depends(get_session),
    ) -> CommitmentLifecycleResponse:
        commitment = session.get(CommitmentModel, commitment_id)
        if commitment is None or commitment.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Commitment not found")
        lifecycle = get_commitment_lifecycle(
            session, commitment, as_of=as_of or date.today()
        )
        return CommitmentLifecycleResponse.model_validate(lifecycle)

    @app.get(
        "/api/v1/workspaces/{workspace_id}/people/{person_id}/timeline",
        response_model=PersonTimelineResponse,
    )
    def get_person_timeline(
        workspace_id: str,
        person_id: str,
        session: Session = Depends(get_session),
    ) -> PersonTimelineResponse:
        person = session.get(PersonModel, person_id)
        if person is None or person.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Person not found")
        events = session.scalars(
            select(CommitmentEventModel)
            .join(CommitmentModel)
            .where(
                CommitmentModel.workspace_id == workspace_id,
                CommitmentEventModel.review_state == "accepted",
                (CommitmentEventModel.actor_id == person_id)
                | (CommitmentModel.current_owner_person_id == person_id),
            )
            .order_by(CommitmentEventModel.sequence, CommitmentEventModel.id)
        ).all()
        return PersonTimelineResponse(
            person_id=person.id,
            person_name=person.display_name,
            events=[_timeline_event_response(event) for event in events],
        )

    @app.get(
        "/api/v1/workspaces/{workspace_id}/topics/{topic_id}/timeline",
        response_model=TopicTimelineResponse,
    )
    def get_topic_timeline(
        workspace_id: str,
        topic_id: str,
        session: Session = Depends(get_session),
    ) -> TopicTimelineResponse:
        topic = session.get(TopicModel, topic_id)
        if topic is None or topic.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Topic not found")
        commitments = session.scalars(
            select(CommitmentModel)
            .where(
                CommitmentModel.workspace_id == workspace_id,
                CommitmentModel.topic_id == topic_id,
            )
            .order_by(CommitmentModel.id)
        ).all()
        return TopicTimelineResponse(
            topic_id=topic.id,
            topic_label=topic.label,
            commitments=[_commitment_timeline_response(item) for item in commitments],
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
        provider = payload.provider or configured_model_provider()
        try:
            if provider == "fixture":
                answer = answer_question(
                    session, workspace_id=workspace_id, question=payload.question
                )
            elif provider == "ollama":
                ollama = OllamaClient()
                answer = answer_question_with_ollama(
                    session,
                    workspace_id=workspace_id,
                    question=payload.question,
                    client=ollama,
                    model=payload.model or ollama.default_model(),
                )
            elif provider == "gemini":
                gemini = GeminiClient()
                answer = answer_question_with_model(
                    session,
                    workspace_id=workspace_id,
                    question=payload.question,
                    client=gemini,
                    model=payload.model or configured_gemini_model(),
                    provider_name="Gemini",
                )
            else:
                raise HTTPException(
                    status_code=500,
                    detail=f"Unsupported model provider: {provider}",
                )
        except (OllamaError, GeminiError) as error:
            raise HTTPException(status_code=503, detail=str(error)) from error
        if answer.answer_status == "supported" and not all(
            citations_are_accessible(
                session,
                workspace_id=workspace_id,
                segment_ids=sentence.evidence_segment_ids,
            )
            for sentence in answer.sentences
        ):
            return QuestionResponse(
                answer_status="insufficient_evidence",
                question=payload.question,
                sentences=[],
                limitations=["One or more answer citations could not be resolved."],
                query_trace_id=answer.query_trace_id,
            )
        return answer

    @app.get(
        "/api/v1/workspaces/{workspace_id}/proposals",
        response_model=ExtractionProposalListResponse,
    )
    def list_proposals(
        workspace_id: str,
        include_resolved: bool = False,
        session: Session = Depends(get_session),
    ) -> ExtractionProposalListResponse:
        query = select(ExtractionProposalModel).where(
            ExtractionProposalModel.workspace_id == workspace_id
        )
        if not include_resolved:
            query = query.where(
                ExtractionProposalModel.review_state.in_(["proposed", "needs_review"])
            )
        proposals = session.scalars(
            query.order_by(ExtractionProposalModel.created_at)
        ).all()
        return ExtractionProposalListResponse(
            proposals=[_proposal_response(session, proposal) for proposal in proposals]
        )

    @app.post(
        "/api/v1/workspaces/{workspace_id}/extraction-runs",
        response_model=ExtractionRunResponse,
    )
    def run_extraction(
        workspace_id: str,
        payload: ExtractionRunRequest,
        session: Session = Depends(get_session),
    ) -> ExtractionRunResponse:
        if session.get(WorkspaceModel, workspace_id) is None:
            raise HTTPException(status_code=404, detail="Workspace not found")
        model = payload.model
        try:
            if payload.provider == "gemini":
                model = model or configured_gemini_model()
                provider = GeminiExtractionProvider(GeminiClient(), model=model)
            else:
                provider = FixtureExtractionProvider()
                model = None
            bundle = build_workspace_evidence_bundle(session, workspace_id)
            run_id = payload.run_id or (
                "extraction-"
                + hashlib.sha256(
                    f"{workspace_id}:{payload.provider}:{model}:"
                    f"{payload.prompt_version}:{','.join(bundle.segment_ids)}".encode(
                        "utf-8"
                    )
                ).hexdigest()[:20]
            )
            run = create_extraction_run(
                session,
                workspace_id=workspace_id,
                provider=provider,
                run_id=run_id,
                provider_name=payload.provider,
                model=model,
                prompt_version=payload.prompt_version,
            )
            session.commit()
        except (GeminiError, ExtractionValidationError, ValueError) as error:
            session.rollback()
            status_code = 503 if isinstance(error, GeminiError) else 422
            raise HTTPException(status_code=status_code, detail=str(error)) from error
        proposals = session.scalars(
            select(ExtractionProposalModel)
            .where(ExtractionProposalModel.run_id == run.id)
            .order_by(ExtractionProposalModel.created_at, ExtractionProposalModel.id)
        ).all()
        return ExtractionRunResponse(
            id=run.id,
            workspace_id=run.workspace_id,
            provider=run.provider,
            model=run.model,
            prompt_version=run.prompt_version,
            status=run.status,
            proposal_count=len(proposals),
            proposals=[_proposal_response(session, proposal) for proposal in proposals],
        )

    @app.post(
        "/api/v1/workspaces/{workspace_id}/proposals/{proposal_id}/review",
        response_model=ProposalReviewResponse,
    )
    def review_extraction_proposal(
        workspace_id: str,
        proposal_id: str,
        payload: ProposalReviewRequest,
        session: Session = Depends(get_session),
    ) -> ProposalReviewResponse:
        proposal = session.get(ExtractionProposalModel, proposal_id)
        if proposal is None or proposal.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Proposal not found")
        try:
            candidate = (
                ExtractionCandidate.model_validate(payload.candidate)
                if payload.action == "edit"
                else None
            )
            reviewed = review_proposal(
                session,
                proposal_id=proposal_id,
                action=payload.action,
                actor=payload.actor,
                edited_candidate=candidate,
            )
            session.commit()
        except (ValueError, ExtractionValidationError) as error:
            session.rollback()
            raise HTTPException(status_code=409, detail=str(error)) from error
        return ProposalReviewResponse(proposal=_proposal_response(session, reviewed))

    @app.get(
        "/api/v1/workspaces/{workspace_id}/actions",
        response_model=ProjectActionListResponse,
    )
    def list_project_actions(
        workspace_id: str,
        action_status: str | None = Query(default=None, alias="status"),
        session: Session = Depends(get_session),
    ) -> ProjectActionListResponse:
        if action_status is not None and action_status not in ACTION_STATUSES:
            raise HTTPException(status_code=422, detail="Unsupported action status")
        query = select(ProjectActionModel).where(
            ProjectActionModel.workspace_id == workspace_id
        )
        if action_status is not None:
            query = query.where(ProjectActionModel.status == action_status)
        actions = session.scalars(
            query.order_by(ProjectActionModel.created_at, ProjectActionModel.id)
        ).all()
        return ProjectActionListResponse(
            actions=[_project_action_response(session, action) for action in actions]
        )

    @app.get(
        "/api/v1/workspaces/{workspace_id}/actions/{action_id}",
        response_model=ProjectActionResponse,
    )
    def get_project_action(
        workspace_id: str,
        action_id: str,
        session: Session = Depends(get_session),
    ) -> ProjectActionResponse:
        action = session.get(ProjectActionModel, action_id)
        if action is None or action.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Project action not found")
        return _project_action_response(session, action)

    @app.patch(
        "/api/v1/workspaces/{workspace_id}/actions/{action_id}",
        response_model=ProjectActionResponse,
    )
    def edit_project_action(
        workspace_id: str,
        action_id: str,
        payload: ProjectActionUpdateRequest,
        session: Session = Depends(get_session),
    ) -> ProjectActionResponse:
        action = session.get(ProjectActionModel, action_id)
        if action is None or action.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Project action not found")
        provided = payload.model_fields_set - {"actor"}
        try:
            update_action(
                session,
                action=action,
                actor=payload.actor,
                title=payload.title,
                topic_label=payload.topic_label,
                owner_person_id=payload.owner_person_id,
                due_date=(payload.due_date.isoformat() if payload.due_date else None),
                provided_fields=provided,
            )
            session.commit()
        except ValueError as error:
            session.rollback()
            raise HTTPException(status_code=409, detail=str(error)) from error
        return _project_action_response(session, action)

    @app.post(
        "/api/v1/workspaces/{workspace_id}/actions/{action_id}/status",
        response_model=ProjectActionResponse,
    )
    def change_project_action_status(
        workspace_id: str,
        action_id: str,
        payload: ProjectActionStatusRequest,
        session: Session = Depends(get_session),
    ) -> ProjectActionResponse:
        action = session.get(ProjectActionModel, action_id)
        if action is None or action.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Project action not found")
        try:
            transition_action(
                session,
                action=action,
                actor=payload.actor,
                status=payload.status,
            )
            session.commit()
        except ValueError as error:
            session.rollback()
            raise HTTPException(status_code=409, detail=str(error)) from error
        return _project_action_response(session, action)

    @app.get(
        "/api/v1/workspaces/{workspace_id}/actions/{action_id}/history",
        response_model=ProjectActionHistoryResponse,
    )
    def project_action_history(
        workspace_id: str,
        action_id: str,
        session: Session = Depends(get_session),
    ) -> ProjectActionHistoryResponse:
        action = session.get(ProjectActionModel, action_id)
        if action is None or action.workspace_id != workspace_id:
            raise HTTPException(status_code=404, detail="Project action not found")
        return ProjectActionHistoryResponse(
            action_id=action.id,
            events=[_project_action_event_response(event) for event in action.events],
        )

    return app


def _proposal_response(
    session: Session, proposal: ExtractionProposalModel
) -> ExtractionProposalResponse:
    """Convert a proposal row into an evidence-linked review response."""

    current = ExtractionCandidate.model_validate(json.loads(proposal.current_json))
    return ExtractionProposalResponse(
        id=proposal.id,
        run_id=proposal.run_id,
        kind=current.kind,
        actor_alias=current.actor_alias,
        topic_label=current.topic_label,
        action=current.action,
        due_date=current.due_date,
        due_date_is_explicit=current.due_date_is_explicit,
        source_segment_ids=list(current.source_segment_ids),
        reason_status=current.reason_status,
        reason_text=current.reason_text,
        proposed_update_of=current.proposed_update_of,
        model_confidence=current.model_confidence,
        review_state=proposal.review_state,
        provider=proposal.run.provider,
        model=proposal.run.model,
        prompt_version=proposal.run.prompt_version,
        analysis=analyze_proposal(session, proposal).model_dump(),
        evidence=[
            ProposalEvidenceResponse(
                id=link.id,
                segment_id=link.segment_id,
                meeting_id=link.segment.transcript.meeting_id,
                speaker=(
                    link.segment.speaker_person.display_name
                    if link.segment.speaker_person
                    else "Unknown"
                ),
                raw_text=link.segment.raw_text,
                line_number=link.segment.line_number,
                timestamp_ms=link.segment.timestamp_ms,
                role=link.role,
                quoted_span=link.quoted_span,
            )
            for link in proposal.evidence_links
        ],
    )


def _project_action_event_response(event) -> ProjectActionEventResponse:
    return ProjectActionEventResponse(
        id=event.id,
        event_type=event.event_type,
        actor=event.actor,
        old_value=json.loads(event.old_json),
        new_value=json.loads(event.new_json),
        sequence=event.sequence,
        created_at=event.created_at,
    )


def _project_action_response(
    session: Session, action: ProjectActionModel
) -> ProjectActionResponse:
    proposal = action.source_proposal
    return ProjectActionResponse(
        id=action.id,
        workspace_id=action.workspace_id,
        source_proposal_id=action.source_proposal_id,
        title=action.title,
        topic_label=action.topic_label,
        owner_person_id=action.owner_person_id,
        owner_name=action.owner.display_name if action.owner else None,
        due_date=(date.fromisoformat(action.due_date) if action.due_date else None),
        status=action.status,
        source_segment_ids=[link.segment_id for link in proposal.evidence_links],
        evidence=[
            ProposalEvidenceResponse(
                id=link.id,
                segment_id=link.segment_id,
                meeting_id=link.segment.transcript.meeting_id,
                speaker=(
                    link.segment.speaker_person.display_name
                    if link.segment.speaker_person
                    else "Unknown"
                ),
                raw_text=link.segment.raw_text,
                line_number=link.segment.line_number,
                timestamp_ms=link.segment.timestamp_ms,
                role=link.role,
                quoted_span=link.quoted_span,
            )
            for link in proposal.evidence_links
        ],
        events=[_project_action_event_response(event) for event in action.events],
    )


def _recording_response(recording: RecordingModel) -> RecordingResponse:
    return RecordingResponse(
        id=recording.id,
        meeting_id=recording.meeting_id,
        original_filename=recording.original_filename,
        media_type=recording.media_type,
        size_bytes=recording.size_bytes,
        duration_ms=recording.duration_ms,
        content_sha256=recording.content_sha256,
        consent_confirmed=recording.consent_confirmed,
        status=recording.status,
        retention_until=recording.retention_until,
    )


def _recording_transcript(
    session: Session, recording: RecordingModel
) -> TranscriptModel | None:
    return session.scalar(
        select(TranscriptModel)
        .where(TranscriptModel.meeting_id == recording.meeting_id)
        .where(TranscriptModel.source_type == "audio")
        .order_by(TranscriptModel.version.desc())
    )


def _transcript_segments(
    session: Session, recording_id: str, transcript: TranscriptModel
) -> list[Segment]:
    corrections = session.scalars(
        select(TranscriptCorrectionModel)
        .where(TranscriptCorrectionModel.recording_id == recording_id)
        .order_by(TranscriptCorrectionModel.created_at, TranscriptCorrectionModel.id)
    ).all()
    latest_text: dict[str, str] = {}
    latest_speaker: dict[str, str] = {}
    for correction in corrections:
        latest_text[correction.segment_id] = correction.corrected_text
        if correction.corrected_speaker_person_id:
            latest_speaker[correction.segment_id] = (
                correction.corrected_speaker_person.display_name
                if correction.corrected_speaker_person
                else "Unknown"
            )
    return [
        Segment(
            id=segment.id,
            speaker=(
                latest_speaker.get(segment.id)
                or (
                    segment.speaker_person.display_name
                    if segment.speaker_person
                    else "Unknown"
                )
            ),
            raw_text=latest_text.get(segment.id, segment.raw_text),
            line_number=segment.line_number,
            timestamp_ms=segment.timestamp_ms,
            end_timestamp_ms=segment.end_timestamp_ms,
        )
        for segment in transcript.segments
    ]


def _timeline_event_response(event: CommitmentEventModel) -> TimelineEventResponse:
    return TimelineEventResponse(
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
        evidence=[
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
        ],
    )


def _commitment_timeline_response(
    commitment: CommitmentModel,
) -> CommitmentTimelineResponse:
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
        events=[
            _timeline_event_response(event)
            for event in sorted(commitment.events, key=lambda item: item.sequence)
            if event.review_state == "accepted"
        ],
    )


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
