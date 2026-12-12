import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.commitment_state import project_commitment_state
from app.main import create_app
from app.models import CommitmentEventModel, EvidenceLinkModel, SegmentModel

FIXTURES = Path(__file__).parents[3] / "data" / "fixtures" / "project_alpha"


def test_full_four_meeting_timeline_preserves_evidence_and_history(
    tmp_path: Path,
) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'timeline.db'}", seed_demo=True)
    )
    meetings = client.get("/api/v1/workspaces/project-alpha/meetings")
    assert [meeting["id"] for meeting in meetings.json()["meetings"]] == [
        "alpha-m1", "alpha-m2", "alpha-m3", "alpha-m4"
    ]
    assert [meeting["segment_count"] for meeting in meetings.json()["meetings"]] == [
        4, 4, 4, 4
    ]
    timeline = client.get("/api/v1/commitments/c-api-pagination/timeline").json()
    assert timeline["current_owner_name"] == "Anna"
    assert timeline["current_due_date"] == "2026-12-10"
    assert timeline["current_status"] == "open"
    assert [event["event_type"] for event in timeline["events"]] == [
        "created",
        "blocked",
        "progress_reported",
        "due_date_changed",
        "dependency_cleared",
        "due_date_reaffirmed",
    ]
    assert [event["sequence"] for event in timeline["events"]] == list(range(1, 7))
    assert [event["evidence"][0]["segment_id"] for event in timeline["events"]] == [
        "alpha-m1-s002",
        "alpha-m2-s002",
        "alpha-m2-s003",
        "alpha-m3-s002",
        "alpha-m4-s001",
        "alpha-m4-s002",
    ]
    for event in timeline["events"]:
        evidence = event["evidence"][0]
        assert evidence["quoted_span"] in evidence["raw_text"]
        assert evidence["meeting_id"] == event["meeting_id"]
        segments = client.get(
            f"/api/v1/meetings/{evidence['meeting_id']}/segments"
        ).json()["segments"]
        assert evidence["segment_id"] in [segment["id"] for segment in segments]

    due_change = timeline["events"][3]
    assert due_change["old_value"]["due_date"] == "2026-12-04"
    assert due_change["new_value"]["due_date"] == "2026-12-10"
    assert due_change["reason_status"] == "explicit"
    assert "not independently verified" in due_change["reason_text"]
    assert timeline["events"][-1]["old_value"] == timeline["events"][-1]["new_value"]
    assert timeline["events"][1]["reason_status"] == "unknown"
    client.close()


def test_seed_restart_and_reimport_are_idempotent(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'timeline.db'}"
    first_app = create_app(url, seed_demo=True)
    first_client = TestClient(first_app)
    for meeting_id, title, started_at in (
        ("alpha-m3", "Sprint Follow-up", "2026-12-07T09:30:00+01:00"),
        ("alpha-m4", "Final QA Check", "2026-12-09T15:00:00+01:00"),
    ):
        response = first_client.post(
            "/api/v1/workspaces/project-alpha/meetings",
            json={
                "meeting_id": meeting_id,
                "title": title,
                "started_at": started_at,
                "timezone": "Europe/Madrid",
                "workspace_name": "Project Alpha",
                "transcript_text": (FIXTURES / f"{meeting_id}.txt").read_text(
                    encoding="utf-8"
                ),
            },
        )
        assert response.status_code == 201
        assert response.json()["status"] == "duplicate"
    first_client.close()
    second_app = create_app(url, seed_demo=True)
    second_client = TestClient(second_app)
    events = second_client.get("/api/v1/commitments/c-api-pagination/timeline")
    assert len(events.json()["events"]) == 6
    with second_app.state.database.session_factory() as session:
        assert session.scalar(select(func.count(CommitmentEventModel.id))) == 6
        assert session.scalar(select(func.count(EvidenceLinkModel.id))) == 6
        assert session.scalar(select(func.count(SegmentModel.id))) == 16
    second_client.close()


def test_projection_replays_history_not_cached_columns(tmp_path: Path) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'projection.db'}", seed_demo=True)
    with app.state.database.session_factory() as session:
        projection = project_commitment_state(session, "c-api-pagination")
        assert projection.due_date == "2026-12-10"
        assert projection.status == "open"
        event = session.get(CommitmentEventModel, "e-pagination-due-changed")
        assert event is not None
        original = event.old_json
        event.old_json = json.dumps({"due_date": "2026-12-05"})
        session.flush()
        with pytest.raises(ValueError, match="Stale previous due date"):
            project_commitment_state(session, "c-api-pagination")
        event.old_json = original
        session.rollback()


def test_existing_two_meeting_seed_is_extended_not_rewritten(tmp_path: Path) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'upgrade.db'}", seed_demo=True)
    with app.state.database.session_factory() as session:
        original = session.get(CommitmentEventModel, "e-pagination-created")
        assert original is not None
        original_json = original.new_json
        assert original_json
    restarted = create_app(f"sqlite:///{tmp_path / 'upgrade.db'}", seed_demo=True)
    with restarted.state.database.session_factory() as session:
        assert session.get(CommitmentEventModel, "e-pagination-created").new_json == (
            original_json
        )
