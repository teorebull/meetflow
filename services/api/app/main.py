"""FastAPI entry point for the MeetFlow foundation slice."""

from datetime import datetime
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .ingestion import parse_transcript
from .schemas import DemoMeetingResponse, Meeting, Segment, Workspace

app = FastAPI(title="MeetFlow API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["GET"],
    allow_headers=["*"],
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


@app.get("/api/v1/demo/meeting", response_model=DemoMeetingResponse)
def get_demo_meeting() -> DemoMeetingResponse:
    """Return one synthetic meeting for the foundation UI."""

    return build_demo_response()
