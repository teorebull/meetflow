import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_workspace_export_preserves_commitment_evidence_in_json_and_markdown(
    tmp_path: Path,
) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'export.db'}", seed_demo=True)
    )

    json_response = client.get(
        "/api/v1/workspaces/project-alpha/export?format=json"
    )
    markdown_response = client.get(
        "/api/v1/workspaces/project-alpha/export?format=markdown"
    )

    assert json_response.status_code == 200
    payload = json.loads(json_response.text)
    assert payload["workspace"]["id"] == "project-alpha"
    assert len(payload["meetings"]) == 4
    assert payload["commitments"][0]["events"][-1]["evidence"][0]["segment_id"]
    assert "API pagination" in markdown_response.text
    assert "alpha-m3-s002" in markdown_response.text
    assert "attachment; filename=\"meetflow-project-alpha.md\"" in (
        markdown_response.headers["content-disposition"]
    )
    client.close()


def test_workspace_export_validates_format_and_workspace(tmp_path: Path) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'export.db'}", seed_demo=True)
    )

    invalid = client.get("/api/v1/workspaces/project-alpha/export?format=csv")
    missing = client.get("/api/v1/workspaces/missing/export?format=json")

    assert invalid.status_code == 422
    assert missing.status_code == 404
    client.close()
