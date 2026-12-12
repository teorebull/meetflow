from pathlib import Path

import pytest

from app.ingestion import (
    ImportConflictError,
    InMemoryImportStore,
    ParseError,
    parse_transcript,
)

FIXTURES = Path(__file__).parents[3] / "data" / "fixtures" / "project_alpha"


def test_parser_preserves_fixture_segments_and_source_locations() -> None:
    text = (FIXTURES / "alpha-m1.txt").read_text(encoding="utf-8")

    transcript = parse_transcript(text, meeting_id="alpha-m1")

    assert transcript.source_hash
    assert [segment.id for segment in transcript.segments] == [
        "alpha-m1-s001",
        "alpha-m1-s002",
        "alpha-m1-s003",
        "alpha-m1-s004",
    ]
    assert transcript.segments[1].speaker == "Anna"
    assert transcript.segments[1].line_number == 2
    assert transcript.segments[1].timestamp_ms == 45 * 60_000


def test_parser_accepts_plain_timestamp_format() -> None:
    transcript = parse_transcript(
        "10:05 Anna: Review the release notes.", meeting_id="meeting-1"
    )

    assert transcript.segments[0].id == "meeting-1-s001"
    assert transcript.segments[0].timestamp_ms == (10 * 60 + 5) * 60_000


@pytest.mark.parametrize(
    "text, expected_message",
    [
        ("Anna: Missing timestamp", "expected 'HH:MM Person: content'"),
        ("[25:00] Anna: Invalid hour", "valid HH:MM"),
        ("[00:10] : Missing speaker", "expected 'HH:MM Person: content'"),
        ("[00:10] Anna:", "expected 'HH:MM Person: content'"),
    ],
)
def test_parser_rejects_malformed_input(text: str, expected_message: str) -> None:
    with pytest.raises(ParseError, match=expected_message):
        parse_transcript(text, meeting_id="meeting-1")


def test_import_is_idempotent_for_same_meeting_and_hash() -> None:
    text = (FIXTURES / "alpha-m1.txt").read_text(encoding="utf-8")
    store = InMemoryImportStore()

    first = store.import_text("alpha-m1", text)
    second = store.import_text("alpha-m1", text)

    assert first.status == "created"
    assert second.status == "duplicate"
    assert second.transcript is first.transcript
    assert len(store) == 1


def test_import_rejects_changed_content_for_existing_meeting() -> None:
    store = InMemoryImportStore()
    store.import_text("alpha-m1", "[00:00] Anna: Original statement.")

    with pytest.raises(ImportConflictError):
        store.import_text("alpha-m1", "[00:00] Anna: Corrected statement.")

    assert len(store) == 1
