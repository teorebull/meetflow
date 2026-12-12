from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_curated_timeline_has_ordered_events_and_exact_evidence(
    tmp_path: Path,
) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'timeline.db'}", seed_demo=True)
    )

    response = client.get("/api/v1/commitments/c-api-pagination/timeline")

    assert response.status_code == 200
    timeline = response.json()
    assert timeline["topic_label"] == "API pagination"
    assert timeline["current_owner_name"] == "Anna"
    assert timeline["current_due_date"] == "2026-12-04"
    assert [event["event_type"] for event in timeline["events"]] == [
        "created",
        "blocked",
    ]
    assert timeline["events"][0]["evidence"][0]["segment_id"] == "alpha-m1-s002"
    assert timeline["events"][1]["evidence"][0]["segment_id"] == "alpha-m2-s002"
    assert timeline["events"][1]["reason_status"] == "unknown"
    assert "not yet establish" in timeline["events"][1]["reason_text"]
    client.close()


def test_curated_seed_is_idempotent_on_restart(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'timeline.db'}"
    first_client = TestClient(create_app(database_url, seed_demo=True))
    first_client.close()

    second_client = TestClient(create_app(database_url, seed_demo=True))
    response = second_client.get("/api/v1/commitments/c-api-pagination/timeline")

    assert response.status_code == 200
    assert len(response.json()["events"]) == 2
    second_client.close()
