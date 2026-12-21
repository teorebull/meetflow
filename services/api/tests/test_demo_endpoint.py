from fastapi.testclient import TestClient

from app.main import app
from app.schemas import DemoMeetingResponse

client = TestClient(app)


def test_demo_endpoint_returns_synthetic_meeting() -> None:
    response = client.get("/api/v1/demo/meeting")

    assert response.status_code == 200
    payload = DemoMeetingResponse.model_validate(response.json())
    assert payload.workspace.id == "project-alpha"
    assert payload.meeting.id == "alpha-m1"
    assert [segment.id for segment in payload.meeting.segments] == [
        "alpha-m1-s001",
        "alpha-m1-s002",
        "alpha-m1-s003",
        "alpha-m1-s004",
    ]


def test_demo_endpoint_is_deterministic() -> None:
    first = client.get("/api/v1/demo/meeting").json()
    second = client.get("/api/v1/demo/meeting").json()

    assert first == second


def test_health_endpoint_reports_ready_service() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "meetflow-api",
        "version": "0.1.0",
    }
