from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def _proposal_by_segment(client: TestClient) -> dict[str, dict[str, object]]:
    response = client.get("/api/v1/workspaces/project-alpha/proposals")
    assert response.status_code == 200
    return {
        proposal["source_segment_ids"][0]: proposal
        for proposal in response.json()["proposals"]
    }


def test_anna_andreu_scenario_preserves_explicit_and_unknown_reasoning(
    tmp_path: Path,
) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'acceptance.db'}", seed_demo=True)
    client = TestClient(app)
    proposals = _proposal_by_segment(client)

    original = proposals["alpha-m1-s002"]
    assert original["analysis"]["commitment"]["status"] == "exact"
    assert original["due_date"] == "2026-12-04"

    dependency = proposals["alpha-m2-s002"]
    dependency_change = dependency["analysis"]["changes"][0]
    assert dependency_change["change_type"] == "dependency"
    assert dependency_change["reason_status"] == "inferred_unconfirmed"
    assert "causal link is unconfirmed" in dependency_change["explanation"]

    revision = proposals["alpha-m3-s002"]
    revision_change = revision["analysis"]["changes"][0]
    assert revision_change["change_type"] == "due_date_changed"
    assert revision_change["old_value"] == {"due_date": "2026-12-04"}
    assert revision_change["new_value"] == {"due_date": "2026-12-10"}
    assert revision_change["reason_status"] == "explicit"

    timeline = client.get("/api/v1/commitments/c-api-pagination/timeline")
    assert timeline.status_code == 200
    assert timeline.json()["current_due_date"] == "2026-12-10"
    assert timeline.json()["events"][3]["reason_status"] == "explicit"
    assert "not independently verified" in timeline.json()["events"][3]["reason_text"]
    client.close()


def test_ambiguous_or_missing_matches_never_become_accepted_facts(
    tmp_path: Path,
) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'acceptance.db'}", seed_demo=True)
    client = TestClient(app)
    proposals = _proposal_by_segment(client)

    dependency = proposals["alpha-m2-s002"]
    assert dependency["review_state"] == "proposed"
    assert dependency["analysis"]["commitment"]["status"] == "suggested"

    accepted_timeline = client.get(
        "/api/v1/commitments/c-api-pagination/timeline"
    ).json()
    assert all(
        event["review_state"] == "accepted"
        for event in accepted_timeline["events"]
    )
    assert not any(
        event["event_type"] == "dependency" for event in accepted_timeline["events"]
    )
    client.close()
