from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_lifecycle_exposes_overdue_projection_as_of_date(tmp_path: Path) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'lifecycle.db'}", seed_demo=True)
    )

    response = client.get(
        "/api/v1/workspaces/project-alpha/commitments/"
        "c-api-pagination/lifecycle?as_of=2026-12-24"
    )

    assert response.status_code == 200
    body = response.json()
    assert body["lifecycle_state"] == "overdue"
    assert body["projected_status"] == "open"
    assert body["due_date"] == "2026-12-10"
    assert body["event_count"] == 6
    client.close()


def test_lifecycle_is_workspace_scoped(tmp_path: Path) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'lifecycle.db'}", seed_demo=True)
    )

    response = client.get(
        "/api/v1/workspaces/other/commitments/c-api-pagination/lifecycle"
    )

    assert response.status_code == 404
    client.close()
