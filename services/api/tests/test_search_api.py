from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_segment_search_returns_workspace_scoped_evidence(tmp_path: Path) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'search.db'}", seed_demo=True)
    )

    response = client.get(
        "/api/v1/workspaces/project-alpha/search/segments",
        params={"q": "authentication pagination", "limit": 10},
    )

    assert response.status_code == 200
    results = response.json()["results"]
    assert results
    readiness = next(
        result for result in results if result["segment_id"] == "alpha-m2-s002"
    )
    assert readiness["meeting_id"] == "alpha-m2"
    assert readiness["speaker"] == "Andreu"
    assert "authentication" in readiness["raw_text"].lower()
    client.close()


def test_segment_search_does_not_cross_workspace_boundaries(tmp_path: Path) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'search.db'}", seed_demo=True)
    )

    response = client.get(
        "/api/v1/workspaces/other-workspace/search/segments",
        params={"q": "authentication"},
    )

    assert response.status_code == 200
    assert response.json()["results"] == []
    client.close()


def test_segment_search_rebuild_is_idempotent(tmp_path: Path) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'search.db'}", seed_demo=True)
    client = TestClient(app)
    first = client.get(
        "/api/v1/workspaces/project-alpha/search/segments",
        params={"q": "pagination"},
    ).json()["results"]
    app.state.database.create_schema()
    second = client.get(
        "/api/v1/workspaces/project-alpha/search/segments",
        params={"q": "pagination"},
    ).json()["results"]

    assert second == first
    client.close()


def test_evidence_resolver_returns_source_or_404_outside_workspace(
    tmp_path: Path,
) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'evidence.db'}", seed_demo=True)
    )

    resolved = client.get(
        "/api/v1/workspaces/project-alpha/evidence/alpha-m3-s002"
    )
    missing = client.get(
        "/api/v1/workspaces/other-workspace/evidence/alpha-m3-s002"
    )

    assert resolved.status_code == 200
    assert resolved.json()["meeting_id"] == "alpha-m3"
    assert resolved.json()["speaker"] == "Anna"
    assert missing.status_code == 404
    client.close()
