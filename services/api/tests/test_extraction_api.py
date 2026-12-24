from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_fixture_extraction_run_is_idempotent(tmp_path: Path) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'extraction.db'}", seed_demo=True)
    )

    first = client.post(
        "/api/v1/workspaces/project-alpha/extraction-runs",
        json={"provider": "fixture", "run_id": "test-extraction-run"},
    )
    second = client.post(
        "/api/v1/workspaces/project-alpha/extraction-runs",
        json={"provider": "fixture", "run_id": "test-extraction-run"},
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["id"] == "test-extraction-run"
    assert first.json()["proposal_count"] == 6
    assert second.json()["proposal_count"] == 6
    assert [item["id"] for item in first.json()["proposals"]] == [
        item["id"] for item in second.json()["proposals"]
    ]
    client.close()


def test_extraction_run_rejects_unknown_workspace(tmp_path: Path) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'extraction.db'}", seed_demo=True)
    )

    response = client.post(
        "/api/v1/workspaces/unknown/extraction-runs",
        json={"provider": "fixture"},
    )

    assert response.status_code == 404
    client.close()
