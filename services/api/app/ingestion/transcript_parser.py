"""Parser for timestamped, speaker-labelled text transcripts."""

import re
from dataclasses import dataclass
from hashlib import sha256

_SEGMENT_PATTERN = re.compile(
    r"^\s*(?:\[(?P<bracket_time>\d{2}:\d{2})\]|(?P<plain_time>\d{2}:\d{2}))"
    r"\s+(?P<speaker>[^:]+):\s*(?P<text>\S.*)$"
)


class ParseError(ValueError):
    """Raised when transcript input cannot be parsed without guessing."""


@dataclass(frozen=True)
class ParsedSegment:
    """A parsed source segment with deterministic identity and location."""

    id: str
    speaker: str
    raw_text: str
    line_number: int
    timestamp_ms: int
    end_timestamp_ms: int | None = None


@dataclass(frozen=True)
class ParsedTranscript:
    """Canonical transcript content and its source-derived identity."""

    meeting_id: str
    normalized_text: str
    source_hash: str
    segments: tuple[ParsedSegment, ...]
    source_text: str | None = None


def _timestamp_ms(value: str, line_number: int) -> int:
    hours, minutes = (int(part) for part in value.split(":"))
    if hours > 23 or minutes > 59:
        raise ParseError(
            f"Line {line_number}: timestamp must be a valid HH:MM value"
        )
    return (hours * 60 + minutes) * 60_000


def parse_transcript(text: str, meeting_id: str) -> ParsedTranscript:
    """Parse a transcript while preserving line numbers and source text.

    Both ``HH:MM Person: text`` and ``[HH:MM] Person: text`` are accepted
    because the planning pack documents both forms. Blank lines are ignored,
    but any other malformed non-empty line is rejected.
    """

    if not meeting_id.strip():
        raise ParseError("Meeting ID must not be empty")

    normalized_text = text.replace("\r\n", "\n").replace("\r", "\n")
    segments: list[ParsedSegment] = []
    for line_number, line in enumerate(normalized_text.split("\n"), start=1):
        if not line.strip():
            continue
        match = _SEGMENT_PATTERN.match(line)
        if match is None:
            raise ParseError(
                f"Line {line_number}: expected 'HH:MM Person: content'"
            )

        timestamp = match.group("bracket_time") or match.group("plain_time")
        speaker = match.group("speaker").strip()
        content = match.group("text").strip()
        if not speaker:
            raise ParseError(f"Line {line_number}: speaker must not be empty")
        if not content:
            raise ParseError(f"Line {line_number}: content must not be empty")

        segment_number = len(segments) + 1
        segments.append(
            ParsedSegment(
                id=f"{meeting_id}-s{segment_number:03d}",
                speaker=speaker,
                raw_text=content,
                line_number=line_number,
                timestamp_ms=_timestamp_ms(timestamp, line_number),
            )
        )

    if not segments:
        raise ParseError("Transcript must contain at least one segment")

    source_hash = sha256(normalized_text.encode("utf-8")).hexdigest()
    return ParsedTranscript(
        meeting_id=meeting_id,
        normalized_text=normalized_text,
        source_hash=source_hash,
        segments=tuple(segments),
        source_text=normalized_text,
    )
