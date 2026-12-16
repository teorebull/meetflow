from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def _proposals(client: TestClient) -> dict[str, dict[str, object]]:
    response = client.get("/api/v1/workspaces/project-alpha/proposals")
    return {
        proposal["source_segment_ids"][0]: proposal
        for proposal in response.json()["proposals"]
    }


def test_fixture_proposals_get_conservative_matches_and_changes(tmp_path: Path) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'matching.db'}", seed_demo=True)
    client = TestClient(app)
    proposals = _proposals(client)

    due_change = proposals["alpha-m3-s002"]["analysis"]
    assert due_change["actor"]["status"] == "exact"
    assert due_change["topic"]["status"] == "exact"
    assert due_change["commitment"]["status"] == "exact"
    assert due_change["changes"][0]["change_type"] == "due_date_changed"
    assert due_change["changes"][0]["old_value"]["due_date"] == "2026-12-04"
    assert due_change["changes"][0]["new_value"]["due_date"] == "2026-12-10"

    dependency = proposals["alpha-m2-s002"]["analysis"]
    assert dependency["commitment"]["status"] == "suggested"
    assert dependency["changes"][0]["change_type"] == "dependency"
    assert dependency["changes"][0]["reason_status"] == "inferred_unconfirmed"

    progress = proposals["alpha-m2-s003"]["analysis"]
    assert progress["changes"][0]["change_type"] == "status_changed"
    assert progress["changes"][0]["new_value"]["status"] == "in_progress"
    client.close()


def test_person_and_topic_timelines_are_evidence_linked(tmp_path: Path) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'timelines.db'}", seed_demo=True)
    client = TestClient(app)

    person = client.get(
        "/api/v1/workspaces/project-alpha/people/"
        "project-alpha:person:anna/timeline"
    )
    topic = client.get(
        "/api/v1/workspaces/project-alpha/topics/api-pagination/timeline"
    )

    assert person.status_code == 200
    assert person.json()["person_name"] == "Anna"
    assert len(person.json()["events"]) == 6
    assert all(event["evidence"] for event in person.json()["events"])
    assert topic.status_code == 200
    assert topic.json()["topic_label"] == "API pagination"
    assert len(topic.json()["commitments"]) == 1
    assert len(topic.json()["commitments"][0]["events"]) == 6
    client.close()
