from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.mark.parametrize(
    ("question", "status", "required_evidence"),
    [
        (
            "What did Anna originally promise?",
            "supported",
            {"alpha-m1-s002"},
        ),
        (
            "Why was pagination delayed?",
            "supported",
            {"alpha-m1-s002", "alpha-m3-s002"},
        ),
        (
            "What changed between meetings two and four?",
            "supported",
            {"alpha-m2-s002", "alpha-m2-s003", "alpha-m4-s001", "alpha-m4-s002"},
        ),
        (
            "Which decisions were reversed in these four meetings?",
            "supported",
            {"alpha-m4-s003"},
        ),
        (
            "What does Andreu currently own?",
            "partial",
            {"alpha-m1-s003", "alpha-m3-s003", "alpha-m4-s001"},
        ),
    ],
)
def test_golden_question_has_expected_status_and_resolvable_citations(
    tmp_path: Path,
    question: str,
    status: str,
    required_evidence: set[str],
) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'golden.db'}", seed_demo=True)
    )

    response = client.post(
        "/api/v1/workspaces/project-alpha/questions",
        json={"question": question},
    )

    assert response.status_code == 200
    answer = response.json()
    assert answer["answer_status"] == status
    cited = {
        segment_id
        for sentence in answer["sentences"]
        for segment_id in sentence["evidence_segment_ids"]
    }
    assert required_evidence <= cited
    for segment_id in cited:
        resolved = client.get(
            f"/api/v1/workspaces/project-alpha/evidence/{segment_id}"
        )
        assert resolved.status_code == 200
    client.close()
