"""Replay-safe in-memory transcript import service.

Persistence and HTTP import routes are intentionally deferred to Task 3.
"""

from dataclasses import dataclass
from typing import Literal

from .transcript_parser import ParsedTranscript, parse_transcript


class ImportConflictError(ValueError):
    """Raised when an existing meeting ID is submitted with changed content."""


@dataclass(frozen=True)
class ImportResult:
    """Result of creating or safely replaying an import."""

    status: Literal["created", "duplicate"]
    transcript: ParsedTranscript


class InMemoryImportStore:
    """Store one canonical transcript per meeting ID for Task 2."""

    def __init__(self) -> None:
        self._transcripts: dict[str, ParsedTranscript] = {}

    def import_text(self, meeting_id: str, text: str) -> ImportResult:
        parsed = parse_transcript(text, meeting_id)
        existing = self._transcripts.get(meeting_id)
        if existing is None:
            self._transcripts[meeting_id] = parsed
            return ImportResult(status="created", transcript=parsed)

        if existing.source_hash != parsed.source_hash:
            raise ImportConflictError(
                f"Meeting {meeting_id!r} already exists with different "
                "transcript content"
            )

        return ImportResult(status="duplicate", transcript=existing)

    def get(self, meeting_id: str) -> ParsedTranscript | None:
        """Return the canonical transcript, if this meeting was imported."""

        return self._transcripts.get(meeting_id)

    def __len__(self) -> int:
        return len(self._transcripts)
