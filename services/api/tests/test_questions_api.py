from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_supported_question_returns_cited_answer(tmp_path: Path) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'questions.db'}", seed_demo=True)
    )

    response = client.post(
        "/api/v1/workspaces/project-alpha/questions",
        json={"question": "What did Anna originally promise?"},
    )

    assert response.status_code == 200
    answer = response.json()
    assert answer["answer_status"] == "supported"
    assert answer["sentences"] == [
        {
            "text": "Anna committed to implement API pagination by December 4, 2026.",
            "evidence_segment_ids": ["alpha-m1-s002"],
        }
    ]
    assert answer["limitations"] == []
    assert answer["query_trace_id"].startswith("query-")
    client.close()


def test_unsupported_question_abstains_without_citations(tmp_path: Path) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'questions.db'}", seed_demo=True)
    )

    response = client.post(
        "/api/v1/workspaces/project-alpha/questions",
        json={"question": "Did Marc approve the December 12 release?"},
    )

    assert response.status_code == 200
    answer = response.json()
    assert answer["answer_status"] == "insufficient_evidence"
    assert answer["sentences"] == []
    assert answer["limitations"]
    client.close()


def test_question_is_workspace_scoped(tmp_path: Path) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'questions.db'}", seed_demo=True)
    )

    response = client.post(
        "/api/v1/workspaces/other-workspace/questions",
        json={"question": "What did Anna originally promise?"},
    )

    assert response.status_code == 200
    assert response.json()["answer_status"] == "insufficient_evidence"
    client.close()


def test_delay_question_returns_citations_and_limitation(tmp_path: Path) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'questions.db'}", seed_demo=True)
    )

    response = client.post(
        "/api/v1/workspaces/project-alpha/questions",
        json={"question": "Why was the API release delayed?"},
    )

    assert response.status_code == 200
    answer = response.json()
    assert answer["answer_status"] == "supported"
    assert answer["sentences"][0]["evidence_segment_ids"] == [
        "alpha-m1-s002",
        "alpha-m3-s002",
    ]
    assert answer["sentences"][1]["evidence_segment_ids"] == ["alpha-m3-s002"]
    assert "does not independently verify" in answer["limitations"][0]
    client.close()


def test_meeting_comparison_question_is_deterministic_and_cited(
    tmp_path: Path,
) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'questions.db'}", seed_demo=True)
    )

    response = client.post(
        "/api/v1/workspaces/project-alpha/questions",
        json={"question": "What changed between meetings two and four?"},
    )

    assert response.status_code == 200
    answer = response.json()
    assert answer["answer_status"] == "supported"
    assert answer["sentences"][0]["evidence_segment_ids"] == [
        "alpha-m2-s002",
        "alpha-m2-s003",
    ]
    assert answer["sentences"][1]["evidence_segment_ids"] == [
        "alpha-m4-s001",
        "alpha-m4-s002",
    ]
    client.close()
