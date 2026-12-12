"""FastAPI entry point for the MeetFlow foundation slice."""

from datetime import datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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

    return DemoMeetingResponse(
        workspace=Workspace(id="project-alpha", name="Project Alpha"),
        meeting=Meeting(
            id="alpha-m1",
            title="Sprint Planning",
            started_at=datetime.fromisoformat("2026-12-01T10:00:00+01:00"),
            timezone="Europe/Madrid",
            segments=(
                Segment(
                    id="alpha-m1-s001",
                    speaker="Marc",
                    raw_text="We should ship the API pagination changes this sprint.",
                ),
                Segment(
                    id="alpha-m1-s002",
                    speaker="Anna",
                    raw_text="I'll implement the API pagination by Friday, December 4.",
                ),
            ),
        ),
    )


@app.get("/api/v1/demo/meeting", response_model=DemoMeetingResponse)
def get_demo_meeting() -> DemoMeetingResponse:
    """Return one synthetic meeting for the foundation UI."""

    return build_demo_response()
