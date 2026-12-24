from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_activity_graph_groups_relevant_evidence_by_meeting_and_person(
    tmp_path: Path,
) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'activity-graph.db'}", seed_demo=True)
    )

    response = client.get("/api/v1/workspaces/project-alpha/activity-graph")

    assert response.status_code == 200
    body = response.json()
    assert [meeting["id"] for meeting in body["meetings"]] == [
        "alpha-m1",
        "alpha-m2",
        "alpha-m3",
        "alpha-m4",
    ]
    assert {person["name"] for person in body["people"]} == {
        "Anna",
        "Andreu",
        "Marc",
    }
    assert len({person["color"] for person in body["people"]}) == 3
    assert all(cell["count"] == len(cell["items"]) for cell in body["cells"])
    assert any(
        cell["meeting_id"] == "alpha-m3"
        and any(item["statement_type"] == "due_date_changed" for item in cell["items"])
        for cell in body["cells"]
    )
    for cell in body["cells"]:
        for item in cell["items"]:
            for evidence in item["evidence"]:
                resolved = client.get(
                    f"/api/v1/workspaces/project-alpha/evidence/{evidence['segment_id']}"
                )
                assert resolved.status_code == 200
    client.close()


def test_activity_graph_is_workspace_scoped(tmp_path: Path) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'activity-graph.db'}", seed_demo=True)
    )

    response = client.get("/api/v1/workspaces/other/activity-graph")

    assert response.status_code == 404
    client.close()
