from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.extraction import (
    ExtractionCandidate,
    ExtractionValidationError,
    FixtureExtractionProvider,
    StructuredOutputExtractionProvider,
    build_evidence_bundle,
    validate_evidence_references,
)
from app.extraction_persistence import _run_provider, build_workspace_evidence_bundle
from app.ingestion import parse_transcript
from app.main import create_app

FIXTURES = Path(__file__).parents[3] / "data" / "fixtures" / "project_alpha"


def _project_alpha_segments():
    segments = []
    for meeting_id in ("alpha-m1", "alpha-m2", "alpha-m3", "alpha-m4"):
        transcript = (FIXTURES / f"{meeting_id}.txt").read_text(encoding="utf-8")
        segments.extend(parse_transcript(transcript, meeting_id).segments)
    return tuple(segments)


@pytest.mark.anyio
async def test_fixture_provider_returns_evidence_backed_proposals() -> None:
    proposals = await FixtureExtractionProvider().extract(
        _project_alpha_segments(), {"workspace_id": "project-alpha"}
    )

    assert [proposal.source_segment_ids[0] for proposal in proposals] == [
        "alpha-m1-s002",
        "alpha-m2-s002",
        "alpha-m2-s003",
        "alpha-m3-s002",
        "alpha-m4-s001",
        "alpha-m4-s002",
    ]
    assert proposals[0].due_date == date(2026, 12, 4)
    assert proposals[3].proposed_update_of == "c-api-pagination"
    assert proposals[3].reason_status == "explicit"
    assert all(proposal.review_state == "proposed" for proposal in proposals)


@pytest.mark.anyio
async def test_fixture_provider_is_deterministic_and_does_not_mutate_segments() -> None:
    segments = _project_alpha_segments()
    provider = FixtureExtractionProvider()

    first = await provider.extract(segments, {})
    second = await provider.extract(segments, {})

    assert first == second
    assert segments == _project_alpha_segments()


def test_candidate_rejects_explicit_unparsed_due_date() -> None:
    with pytest.raises(ValidationError, match="explicit due date"):
        ExtractionCandidate(
            kind="commitment",
            topic_label="API pagination",
            action="Finish pagination",
            due_date_is_explicit=True,
            source_segment_ids=("alpha-m1-s002",),
        )


def test_candidate_rejects_unknown_reason_with_reason_text() -> None:
    with pytest.raises(ValidationError, match="Unknown reason status"):
        ExtractionCandidate(
            kind="blocker",
            topic_label="Authentication",
            action="Wait for authentication",
            source_segment_ids=("alpha-m2-s002",),
            reason_text="This is speculative.",
        )


def test_evidence_validation_rejects_missing_segment() -> None:
    candidate = ExtractionCandidate(
        kind="commitment",
        topic_label="API pagination",
        action="Finish pagination",
        source_segment_ids=("missing-segment",),
    )

    with pytest.raises(ExtractionValidationError, match="missing-segment"):
        validate_evidence_references(candidates=[candidate], segments=[])


def test_evidence_bundle_is_bounded_without_truncating_source_text() -> None:
    segments = _project_alpha_segments()

    bundle = build_evidence_bundle(
        segments,
        workspace_id="project-alpha",
        max_segments=2,
        max_characters=10_000,
    )

    assert bundle.segment_ids == ("alpha-m1-s001", "alpha-m1-s002")
    assert bundle.omitted_segment_count == len(segments) - 2
    assert bundle.segments[0].raw_text == segments[0].raw_text
    assert bundle.context()["workspace_id"] == "project-alpha"


def test_evidence_bundle_skips_segments_that_exceed_character_budget() -> None:
    segments = _project_alpha_segments()

    bundle = build_evidence_bundle(
        segments,
        workspace_id="project-alpha",
        max_segments=40,
        max_characters=len(segments[0].raw_text),
    )

    assert bundle.segment_ids == (segments[0].id,)
    assert bundle.character_count == len(segments[0].raw_text)
    assert bundle.omitted_segment_count == len(segments) - 1


def test_workspace_evidence_bundle_does_not_cross_workspace(tmp_path: Path) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'evidence.db'}", seed_demo=True)

    with app.state.database.session_factory() as session:
        project_bundle = build_workspace_evidence_bundle(session, "project-alpha")
        other_bundle = build_workspace_evidence_bundle(session, "other-workspace")

    assert project_bundle.segments
    assert all(segment.id.startswith("alpha-") for segment in project_bundle.segments)
    assert other_bundle.segments == ()


@pytest.mark.anyio
async def test_sync_provider_bridge_works_inside_an_active_event_loop() -> None:
    proposals = _run_provider(
        FixtureExtractionProvider(), _project_alpha_segments(), "project-alpha"
    )

    assert len(proposals) == 6
    assert proposals[0].source_segment_ids == ("alpha-m1-s002",)


@pytest.mark.anyio
async def test_structured_provider_validates_opt_in_model_output() -> None:
    seen: dict[str, object] = {}

    async def generator(
        segments: list[dict[str, object]], context: dict[str, object]
    ) -> object:
        seen["segment_ids"] = [segment["id"] for segment in segments]
        seen["context"] = context
        return {
            "proposals": [
                {
                    "kind": "commitment",
                    "actor_alias": "Anna",
                    "topic_label": "API pagination",
                    "action": "Finish pagination",
                    "due_date": "2026-12-04",
                    "due_date_is_explicit": True,
                    "source_segment_ids": ["alpha-m1-s002"],
                    "reason_status": "unknown",
                    "review_state": "proposed",
                }
            ]
        }

    segments = _project_alpha_segments()
    proposals = await StructuredOutputExtractionProvider(generator).extract(
        segments, {"workspace_id": "project-alpha"}
    )

    assert proposals[0].due_date == date(2026, 12, 4)
    assert "alpha-m1-s002" in seen["segment_ids"]
    assert seen["context"] == {"workspace_id": "project-alpha"}


@pytest.mark.anyio
async def test_structured_provider_rejects_untrusted_or_unanchored_output() -> None:
    async def generator(
        segments: list[dict[str, object]], context: dict[str, object]
    ) -> object:
        del segments, context
        return [
            {
                "kind": "commitment",
                "topic_label": "API pagination",
                "action": "Invent a deadline",
                "source_segment_ids": ["not-in-transcript"],
            }
        ]

    with pytest.raises(ExtractionValidationError, match="not-in-transcript"):
        await StructuredOutputExtractionProvider(generator).extract(
            _project_alpha_segments(), {}
        )
