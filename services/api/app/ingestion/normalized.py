"""Provider-neutral transcript representation used by all connectors."""

from dataclasses import dataclass


@dataclass(frozen=True)
class NormalizedTranscriptSegment:
    id: str
    speaker_id: str | None
    speaker_name: str | None
    text: str
    start_ms: int
    end_ms: int | None
    source_reference: str


@dataclass(frozen=True)
class NormalizedTranscript:
    meeting_id: str
    platform: str
    source_format: str
    source_text: str
    source_hash: str
    segments: tuple[NormalizedTranscriptSegment, ...]
