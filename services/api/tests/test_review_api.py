from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.models import (
    CommitmentEventModel,
    CommitmentModel,
    ExtractionProposalModel,
    ExtractionRunModel,
    ProjectActionEventModel,
    ProjectActionModel,
    ReviewActionModel,
)


def test_review_queue_exposes_fixture_proposals_and_evidence(tmp_path: Path) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'review.db'}", seed_demo=True)
    client = TestClient(app)

    response = client.get("/api/v1/workspaces/project-alpha/proposals")

    assert response.status_code == 200
    proposals = response.json()["proposals"]
    assert len(proposals) == 6
    assert all(proposal["review_state"] == "proposed" for proposal in proposals)
    assert proposals[0]["provider"] == "fixture"
    assert proposals[0]["evidence"][0]["segment_id"] == "alpha-m1-s002"
    assert proposals[0]["evidence"][0]["quoted_span"] in (
        proposals[0]["evidence"][0]["raw_text"]
    )
    client.close()


def test_accept_and_reject_are_audited_without_rewriting_timeline(
    tmp_path: Path,
) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'review.db'}", seed_demo=True)
    client = TestClient(app)
    proposals = client.get("/api/v1/workspaces/project-alpha/proposals").json()[
        "proposals"
    ]

    accepted_id = proposals[0]["id"]
    rejected_id = proposals[1]["id"]
    accepted = client.post(
        f"/api/v1/workspaces/project-alpha/proposals/{accepted_id}/review",
        json={"action": "accept", "actor": "local-user"},
    )
    rejected = client.post(
        f"/api/v1/workspaces/project-alpha/proposals/{rejected_id}/review",
        json={"action": "reject", "actor": "local-user"},
    )

    assert accepted.status_code == 200
    assert accepted.json()["proposal"]["review_state"] == "accepted"
    assert rejected.status_code == 200
    assert rejected.json()["proposal"]["review_state"] == "rejected"
    assert len(
        client.get("/api/v1/workspaces/project-alpha/proposals").json()["proposals"]
    ) == 4
    timeline = client.get("/api/v1/commitments/c-api-pagination/timeline").json()
    assert len(timeline["events"]) == 6
    with app.state.database.session_factory() as session:
        assert session.query(CommitmentEventModel).count() == 6
        assert session.query(ReviewActionModel).count() == 2
    client.close()


def test_edit_preserves_original_payload_and_requires_re_review(tmp_path: Path) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'review.db'}", seed_demo=True)
    client = TestClient(app)
    proposal = client.get("/api/v1/workspaces/project-alpha/proposals").json()[
        "proposals"
    ][0]
    edited = {
        key: proposal[key]
        for key in (
            "kind",
            "actor_alias",
            "topic_label",
            "action",
            "due_date",
            "due_date_is_explicit",
            "source_segment_ids",
            "reason_status",
            "reason_text",
            "proposed_update_of",
            "model_confidence",
            "review_state",
        )
    }
    edited["action"] = "Finish API pagination"

    response = client.post(
        f"/api/v1/workspaces/project-alpha/proposals/{proposal['id']}/review",
        json={"action": "edit", "actor": "local-user", "candidate": edited},
    )

    assert response.status_code == 200
    assert response.json()["proposal"]["action"] == "Finish API pagination"
    assert response.json()["proposal"]["review_state"] == "needs_review"
    with app.state.database.session_factory() as session:
        row = session.get(ExtractionProposalModel, proposal["id"])
        assert row is not None
        assert '"action": "Implement API pagination"' in row.original_json
        assert '"action": "Finish API pagination"' in row.current_json
        assert session.query(ReviewActionModel).count() == 1
    client.close()


def test_fixture_extraction_seed_is_idempotent_across_restart(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'review.db'}"
    first = create_app(url, seed_demo=True)
    first_client = TestClient(first)
    assert len(
        first_client.get("/api/v1/workspaces/project-alpha/proposals").json()[
            "proposals"
        ]
    ) == 6
    first_client.close()

    second = create_app(url, seed_demo=True)
    second_client = TestClient(second)
    proposals = second_client.get(
        "/api/v1/workspaces/project-alpha/proposals"
    ).json()["proposals"]
    assert len(proposals) == 6
    with second.state.database.session_factory() as session:
        assert session.query(ExtractionRunModel).count() == 1
        assert session.query(ExtractionProposalModel).count() == 6
    second_client.close()


def test_accepting_a_proposal_creates_one_internal_action_with_evidence(
    tmp_path: Path,
) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'actions.db'}", seed_demo=True)
    client = TestClient(app)
    proposal = client.get("/api/v1/workspaces/project-alpha/proposals").json()[
        "proposals"
    ][0]

    accepted = client.post(
        f"/api/v1/workspaces/project-alpha/proposals/{proposal['id']}/review",
        json={"action": "accept", "actor": "local-user"},
    )
    actions = client.get("/api/v1/workspaces/project-alpha/actions")

    assert accepted.status_code == 200
    assert actions.status_code == 200
    action = actions.json()["actions"][0]
    assert action["source_proposal_id"] == proposal["id"]
    assert action["title"] == proposal["action"]
    assert action["due_date"] == proposal["due_date"]
    assert action["owner_person_id"] is None
    assert action["status"] == "open"
    assert action["source_segment_ids"] == ["alpha-m1-s002"]
    assert len(action["evidence"]) == 1
    assert len(action["events"]) == 1
    assert action["events"][0]["event_type"] == "created"
    client.close()


def test_accepting_the_same_proposal_again_is_idempotent_and_rejection_creates_none(
    tmp_path: Path,
) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'actions.db'}", seed_demo=True)
    client = TestClient(app)
    proposals = client.get("/api/v1/workspaces/project-alpha/proposals").json()[
        "proposals"
    ]
    accepted_id = proposals[0]["id"]
    rejected_id = proposals[1]["id"]
    review_url = "/api/v1/workspaces/project-alpha/proposals"

    first = client.post(
        f"{review_url}/{accepted_id}/review",
        json={"action": "accept", "actor": "local-user"},
    )
    repeated = client.post(
        f"{review_url}/{accepted_id}/review",
        json={"action": "accept", "actor": "local-user"},
    )
    rejected = client.post(
        f"{review_url}/{rejected_id}/review",
        json={"action": "reject", "actor": "local-user"},
    )

    assert first.status_code == 200
    assert repeated.status_code == 200
    assert rejected.status_code == 200
    with app.state.database.session_factory() as session:
        assert session.query(ProjectActionModel).count() == 1
        assert session.query(ProjectActionEventModel).count() == 1
    client.close()


def test_internal_action_edits_and_status_transitions_are_append_only(
    tmp_path: Path,
) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'actions.db'}", seed_demo=True)
    client = TestClient(app)
    proposal = client.get("/api/v1/workspaces/project-alpha/proposals").json()[
        "proposals"
    ][0]
    client.post(
        f"/api/v1/workspaces/project-alpha/proposals/{proposal['id']}/review",
        json={"action": "accept", "actor": "local-user"},
    )
    action = client.get("/api/v1/workspaces/project-alpha/actions").json()[
        "actions"
    ][0]

    edited = client.patch(
        f"/api/v1/workspaces/project-alpha/actions/{action['id']}",
        json={"actor": "local-user", "title": "Finish pagination"},
    )
    transitioned = client.post(
        f"/api/v1/workspaces/project-alpha/actions/{action['id']}/status",
        json={"actor": "local-user", "status": "in_progress"},
    )
    history = client.get(
        f"/api/v1/workspaces/project-alpha/actions/{action['id']}/history"
    )

    assert edited.status_code == 200
    assert edited.json()["title"] == "Finish pagination"
    assert transitioned.status_code == 200
    assert transitioned.json()["status"] == "in_progress"
    assert history.status_code == 200
    assert [event["event_type"] for event in history.json()["events"]] == [
        "created",
        "updated",
        "status_changed",
    ]
    with app.state.database.session_factory() as session:
        assert session.query(ProjectActionEventModel).count() == 3
    client.close()


def test_action_workspace_isolation_and_invalid_transitions_are_rejected(
    tmp_path: Path,
) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'actions.db'}", seed_demo=True)
    client = TestClient(app)
    proposal = client.get("/api/v1/workspaces/project-alpha/proposals").json()[
        "proposals"
    ][0]
    client.post(
        f"/api/v1/workspaces/project-alpha/proposals/{proposal['id']}/review",
        json={"action": "accept", "actor": "local-user"},
    )
    action_id = client.get("/api/v1/workspaces/project-alpha/actions").json()[
        "actions"
    ][0]["id"]

    wrong_workspace = client.get(f"/api/v1/workspaces/other/actions/{action_id}")
    invalid_status = client.post(
        f"/api/v1/workspaces/project-alpha/actions/{action_id}/status",
        json={"actor": "local-user", "status": "blocked"},
    )
    empty_edit = client.patch(
        f"/api/v1/workspaces/project-alpha/actions/{action_id}",
        json={"actor": "local-user"},
    )

    assert wrong_workspace.status_code == 404
    assert invalid_status.status_code == 422
    assert empty_edit.status_code == 409
    client.close()


def test_accepting_edited_proposal_appends_commitment_event_and_updates_lifecycle(
    tmp_path: Path,
) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'commitment-events.db'}", seed_demo=True)
    client = TestClient(app)
    proposal = next(
        item
        for item in client.get("/api/v1/workspaces/project-alpha/proposals").json()[
            "proposals"
        ]
        if item["source_segment_ids"] == ["alpha-m4-s002"]
    )
    edited = {
        key: proposal[key]
        for key in (
            "kind",
            "actor_alias",
            "topic_label",
            "action",
            "due_date",
            "due_date_is_explicit",
            "source_segment_ids",
            "reason_status",
            "reason_text",
            "proposed_update_of",
            "model_confidence",
            "review_state",
        )
    }
    edited["action"] = "Completed API pagination"
    edited_response = client.post(
        f"/api/v1/workspaces/project-alpha/proposals/{proposal['id']}/review",
        json={"action": "edit", "actor": "local-user", "candidate": edited},
    )
    accepted = client.post(
        f"/api/v1/workspaces/project-alpha/proposals/{proposal['id']}/review",
        json={"action": "accept", "actor": "local-user"},
    )
    repeated = client.post(
        f"/api/v1/workspaces/project-alpha/proposals/{proposal['id']}/review",
        json={"action": "accept", "actor": "local-user"},
    )

    assert edited_response.status_code == 200
    assert accepted.status_code == 200
    assert repeated.status_code == 200
    timeline = client.get("/api/v1/commitments/c-api-pagination/timeline").json()
    assert len(timeline["events"]) == 7
    assert timeline["events"][-1]["event_type"] == "status_changed"
    lifecycle = client.get(
        "/api/v1/workspaces/project-alpha/commitments/"
        "c-api-pagination/lifecycle?as_of=2026-12-24"
    ).json()
    assert lifecycle["lifecycle_state"] == "completed"
    assert lifecycle["projected_status"] == "completed"
    with app.state.database.session_factory() as session:
        assert session.query(CommitmentEventModel).count() == 7
        event = session.query(CommitmentEventModel).filter_by(sequence=7).one()
        assert event.review_state == "accepted"
        assert len(event.evidence_links) == 1
        assert event.evidence_links[0].segment_id == "alpha-m4-s002"
    client.close()


def test_accepting_historical_change_rejects_stale_timeline_update(
    tmp_path: Path,
) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'stale-events.db'}", seed_demo=True)
    client = TestClient(app)
    proposal = next(
        item
        for item in client.get("/api/v1/workspaces/project-alpha/proposals").json()[
            "proposals"
        ]
        if item["source_segment_ids"] == ["alpha-m1-s002"]
    )
    edited = {
        key: proposal[key]
        for key in (
            "kind",
            "actor_alias",
            "topic_label",
            "action",
            "due_date",
            "due_date_is_explicit",
            "source_segment_ids",
            "reason_status",
            "reason_text",
            "proposed_update_of",
            "model_confidence",
            "review_state",
        )
    }
    edited["action"] = "Completed API pagination"
    edited_response = client.post(
        f"/api/v1/workspaces/project-alpha/proposals/{proposal['id']}/review",
        json={"action": "edit", "actor": "local-user", "candidate": edited},
    )
    accepted = client.post(
        f"/api/v1/workspaces/project-alpha/proposals/{proposal['id']}/review",
        json={"action": "accept", "actor": "local-user"},
    )

    assert edited_response.status_code == 200
    assert accepted.status_code == 409
    with app.state.database.session_factory() as session:
        assert session.query(CommitmentEventModel).count() == 6
        row = session.get(ExtractionProposalModel, proposal["id"])
        assert row is not None
        assert row.review_state == "needs_review"
    client.close()


def test_accepting_commitment_with_exact_new_topic_creates_timeline_history(
    tmp_path: Path,
) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'new-commitment.db'}", seed_demo=True)
    client = TestClient(app)
    proposal = next(
        item
        for item in client.get("/api/v1/workspaces/project-alpha/proposals").json()[
            "proposals"
        ]
        if item["source_segment_ids"] == ["alpha-m4-s002"]
    )
    edited = {
        key: proposal[key]
        for key in (
            "kind",
            "actor_alias",
            "topic_label",
            "action",
            "due_date",
            "due_date_is_explicit",
            "source_segment_ids",
            "reason_status",
            "reason_text",
            "proposed_update_of",
            "model_confidence",
            "review_state",
        )
    }
    edited.update(
        {
            "kind": "commitment",
            "topic_label": "Authentication readiness",
            "action": "Document authentication readiness",
            "due_date": "2026-12-11",
            "due_date_is_explicit": True,
            "proposed_update_of": None,
        }
    )
    edited_response = client.post(
        f"/api/v1/workspaces/project-alpha/proposals/{proposal['id']}/review",
        json={"action": "edit", "actor": "local-user", "candidate": edited},
    )
    accepted = client.post(
        f"/api/v1/workspaces/project-alpha/proposals/{proposal['id']}/review",
        json={"action": "accept", "actor": "local-user"},
    )

    assert edited_response.status_code == 200
    assert accepted.status_code == 200
    with app.state.database.session_factory() as session:
        commitment = session.query(CommitmentModel).filter_by(
            action="Document authentication readiness"
        ).one()
        assert commitment.current_due_date == "2026-12-11"
        assert len(commitment.events) == 1
        assert commitment.events[0].event_type == "created"
        assert commitment.events[0].evidence_links[0].segment_id == "alpha-m4-s002"
    client.close()
