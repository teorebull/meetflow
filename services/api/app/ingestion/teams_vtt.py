"""Deterministic parser for Teams WebVTT transcript exports."""

from __future__ import annotations

import html
import re
from hashlib import sha256
from pathlib import Path

from .normalized import NormalizedTranscript, NormalizedTranscriptSegment
from .transcript_parser import ParsedSegment, ParsedTranscript

_TIMING = re.compile(
    r"^(?P<start>\d{2}:\d{2}:\d{2}(?:\.\d{3})?)\s+-->\s+"
    r"(?P<end>\d{2}:\d{2}:\d{2}(?:\.\d{3})?)"
)
_VOICE = re.compile(r"<v\s+([^>]+)>(.*?)</v>", re.DOTALL | re.IGNORECASE)


class TeamsVttParseError(ValueError):
    """Raised when a Teams VTT cannot be parsed without guessing."""


def _time_ms(value: str) -> int:
    hours, minutes, seconds = value.split(":")
    if "." in seconds:
        whole, millis = seconds.split(".", 1)
        milliseconds = int(millis.ljust(3, "0")[:3])
    else:
        whole, milliseconds = seconds, 0
    return (
        (int(hours) * 60 * 60 + int(minutes) * 60 + int(whole)) * 1000
        + milliseconds
    )


def _speaker_id(meeting_id: str, speaker_name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", speaker_name.lower()).strip("-")
    return f"{meeting_id}:speaker:{slug or 'unknown'}"


def parse_teams_vtt(text: str, meeting_id: str) -> NormalizedTranscript:
    """Parse Teams cues while retaining source cue references and raw VTT."""

    if not meeting_id.strip():
        raise TeamsVttParseError("Meeting ID must not be empty")
    source_text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = source_text.split("\n")
    segments: list[NormalizedTranscriptSegment] = []
    index = 0
    cue_number = 0
    while index < len(lines):
        line = lines[index].strip()
        if not line or line == "WEBVTT" or line.startswith("NOTE"):
            index += 1
            continue
        if not _TIMING.match(line):
            index += 1
            continue
        timing = _TIMING.match(line)
        assert timing is not None
        start_ms = _time_ms(timing.group("start"))
        end_ms = _time_ms(timing.group("end"))
        if end_ms < start_ms:
            raise TeamsVttParseError(f"Cue at line {index + 1} has invalid timing")
        index += 1
        cue_lines: list[str] = []
        while index < len(lines) and lines[index].strip():
            cue_lines.append(lines[index].strip())
            index += 1
        cue_text = html.unescape(" ".join(cue_lines)).strip()
        voice = _VOICE.search(cue_text)
        if voice is None:
            speaker_name = "Unknown"
            content = re.sub(r"<[^>]+>", "", cue_text).strip()
        else:
            speaker_name = html.unescape(voice.group(1).strip())
            content = re.sub(r"<[^>]+>", "", voice.group(2)).strip()
        if not content:
            raise TeamsVttParseError(f"Cue at line {index + 1} has no text")
        cue_number += 1
        segments.append(
            NormalizedTranscriptSegment(
                id=f"{meeting_id}-s{cue_number:03d}",
                speaker_id=(
                    None
                    if speaker_name == "Unknown"
                    else _speaker_id(meeting_id, speaker_name)
                ),
                speaker_name=speaker_name,
                text=content,
                start_ms=start_ms,
                end_ms=end_ms,
                source_reference=f"vtt-cue-{cue_number}",
            )
        )
    if not segments:
        raise TeamsVttParseError("Teams VTT must contain at least one timed cue")
    return NormalizedTranscript(
        meeting_id=meeting_id,
        platform="microsoft_teams",
        source_format="webvtt",
        source_text=source_text,
        source_hash=sha256(source_text.encode("utf-8")).hexdigest(),
        segments=tuple(segments),
    )


def parse_teams_vtt_file(path: Path, meeting_id: str) -> NormalizedTranscript:
    return parse_teams_vtt(path.read_text(encoding="utf-8-sig"), meeting_id)


def normalized_to_parsed_transcript(
    transcript: NormalizedTranscript,
) -> ParsedTranscript:
    return ParsedTranscript(
        meeting_id=transcript.meeting_id,
        normalized_text="\n".join(
            f"[{segment.start_ms}] {segment.speaker_name or 'Unknown'}: "
            f"{segment.text}"
            for segment in transcript.segments
        ),
        source_hash=transcript.source_hash,
        source_text=transcript.source_text,
        segments=tuple(
            ParsedSegment(
                id=segment.id,
                speaker=segment.speaker_name or "Unknown",
                raw_text=segment.text,
                line_number=index,
                timestamp_ms=segment.start_ms,
                end_timestamp_ms=segment.end_ms,
            )
            for index, segment in enumerate(transcript.segments, start=1)
        ),
    )
