from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app

FIXTURES = Path(__file__).parents[3] / "data" / "fixtures" / "project_alpha"


def _payload(meeting_id: str = "alpha-m1") -> dict[str, object]:
    return {
        "meeting_id": meeting_id,
        "title": "Sprint Planning",
        "started_at": "2026-12-01T10:00:00+01:00",
        "timezone": "Europe/Madrid",
        "transcript_text": (FIXTURES / f"{meeting_id}.txt").read_text(
            encoding="utf-8"
        ),
        "workspace_name": "Project Alpha",
    }


def test_import_list_and_segment_inspection_survive_new_app(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'meetflow.db'}"
    first_client = TestClient(create_app(database_url))

    response = first_client.post(
        "/api/v1/workspaces/project-alpha/meetings", json=_payload()
    )
    assert response.status_code == 201
    assert response.json()["status"] == "created"
    assert response.json()["meeting"]["segment_count"] == 4

    listed = first_client.get("/api/v1/workspaces/project-alpha/meetings")
    assert listed.status_code == 200
    assert [meeting["id"] for meeting in listed.json()["meetings"]] == ["alpha-m1"]

    segments = first_client.get("/api/v1/meetings/alpha-m1/segments")
    assert segments.status_code == 200
    assert segments.json()["segments"][1]["id"] == "alpha-m1-s002"
    first_client.close()

    restarted_client = TestClient(create_app(database_url))
    assert restarted_client.get(
        "/api/v1/workspaces/project-alpha/meetings"
    ).json()["meetings"][0]["id"] == "alpha-m1"
    restarted_client.close()


def test_repeated_import_is_idempotent(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{tmp_path / 'meetflow.db'}"))
    path = "/api/v1/workspaces/project-alpha/meetings"

    first = client.post(path, json=_payload())
    second = client.post(path, json=_payload())

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["status"] == "duplicate"
    assert len(client.get(path).json()["meetings"]) == 1
    client.close()


def test_changed_reimport_is_rejected_without_overwriting_data(
    tmp_path: Path,
) -> None:
    client = TestClient(create_app(f"sqlite:///{tmp_path / 'meetflow.db'}"))
    path = "/api/v1/workspaces/project-alpha/meetings"
    client.post(path, json=_payload())
    changed = _payload()
    changed["transcript_text"] = "[00:00] Anna: Changed evidence."

    response = client.post(path, json=changed)

    assert response.status_code == 409
    assert len(client.get(path).json()["meetings"]) == 1
    client.close()


def test_malformed_import_returns_validation_error(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{tmp_path / 'meetflow.db'}"))
    payload = _payload()
    payload["transcript_text"] = "Anna: missing timestamp"

    response = client.post(
        "/api/v1/workspaces/project-alpha/meetings", json=payload
    )

    assert response.status_code == 422
    assert "expected" in response.json()["detail"]
    client.close()


def test_teams_vtt_import_is_idempotent_and_preserves_source_metadata(
    tmp_path: Path,
) -> None:
    client = TestClient(create_app(f"sqlite:///{tmp_path / 'meetflow.db'}"))
    payload = {
        "meeting_id": "teams-m1",
        "title": "Teams planning",
        "started_at": "2026-12-25T10:00:00Z",
        "timezone": "UTC",
        "source_format": "teams_vtt",
        "transcript_text": (
            "WEBVTT\n\n"
            "00:00:01.000 --> 00:00:03.000\n"
            "<v Anna>We will ship the API on Friday.</v>\n"
        ),
    }
    first = client.post("/api/v1/workspaces/project-alpha/meetings", json=payload)
    second = client.post("/api/v1/workspaces/project-alpha/meetings", json=payload)

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["status"] == "duplicate"
    segments = client.get("/api/v1/meetings/teams-m1/segments")
    assert segments.json()["segments"][0]["speaker"] == "Anna"
    assert segments.json()["segments"][0]["end_timestamp_ms"] == 3000
    client.close()
