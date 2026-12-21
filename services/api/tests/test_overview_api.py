from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_workspace_overview_returns_deterministic_seeded_summary(
    tmp_path: Path,
) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'overview.db'}", seed_demo=True)
    client = TestClient(app)

    response = client.get("/api/v1/workspaces/project-alpha/overview")

    assert response.status_code == 200
    overview = response.json()
    assert overview["workspace_id"] == "project-alpha"
    assert overview["meeting_count"] == 4
    assert overview["active_commitment_count"] == 1
    assert overview["open_decision_count"] == 0
    assert overview["review_count"] == 6
    assert len(overview["recent_activity"]) == 6
    assert overview["recent_activity"][0]["activity_type"] == "commitment_event"
    assert overview["upcoming_actions"] == []
    client.close()


def test_workspace_overview_includes_accepted_action_and_is_workspace_scoped(
    tmp_path: Path,
) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'overview.db'}", seed_demo=True)
    client = TestClient(app)
    proposal = client.get("/api/v1/workspaces/project-alpha/proposals").json()[
        "proposals"
    ][0]
    client.post(
        f"/api/v1/workspaces/project-alpha/proposals/{proposal['id']}/review",
        json={"action": "accept", "actor": "local-user"},
    )

    response = client.get("/api/v1/workspaces/project-alpha/overview")
    missing = client.get("/api/v1/workspaces/unknown/overview")

    assert response.status_code == 200
    assert len(response.json()["upcoming_actions"]) == 1
    assert response.json()["upcoming_actions"][0]["owner_name"] is None
    assert missing.status_code == 404
    client.close()
