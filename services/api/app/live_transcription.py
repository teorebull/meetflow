"""In-memory live microphone session contracts and state."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .audio import (
    FasterWhisperTranscriptionProvider,
    FixtureTranscriptionProvider,
    TranscribedSegment,
    normalize_live_audio,
    recording_duration_ms,
    save_recording,
    transcribe_recording,
)


@dataclass
class LiveTranscriptionSession:
    id: str
    workspace_id: str
    title: str
    started_at: datetime
    timezone: str
    provider: str
    model_size: str
    consent_confirmed: bool
    audio_source: str = "microphone"
    media_type: str = "audio/webm"
    meeting_id: str = ""
    temp_path: str | None = None
    status: str = "recording"
    chunks: list[bytes] = field(default_factory=list)
    final_audio_data: bytes | None = None
    provisional_segments: list[TranscribedSegment] = field(default_factory=list)
    offset_ms: int = 0
    recording_id: str | None = None
    transcript_id: str | None = None
    extraction_run_id: str | None = None
    extraction_status: str = "pending"
    finalized_segments: list[TranscribedSegment] = field(default_factory=list)


def session_payload(session: LiveTranscriptionSession) -> dict[str, object]:
    return {
        "id": session.id,
        "workspace_id": session.workspace_id,
        "title": session.title,
        "started_at": session.started_at.isoformat(),
        "timezone": session.timezone,
        "provider": session.provider,
        "model_size": session.model_size,
        "consent_confirmed": session.consent_confirmed,
        "audio_source": session.audio_source,
        "status": session.status,
        "recording_id": session.recording_id,
        "transcript_id": session.transcript_id,
        "extraction_run_id": session.extraction_run_id,
        "extraction_status": session.extraction_status,
        "provisional_segments": [
            {
                "id": f"{session.id}-s{index:03d}",
                "speaker": segment.speaker or "Unknown",
                "raw_text": segment.text,
                "line_number": index,
                "timestamp_ms": segment.start_ms,
                "end_timestamp_ms": segment.end_ms,
            }
            for index, segment in enumerate(session.provisional_segments, start=1)
        ],
        "finalized_segments": [
            {
                "id": f"{session.id}-final-s{index:03d}",
                "speaker": segment.speaker or "Unknown",
                "raw_text": segment.text,
                "line_number": index,
                "timestamp_ms": segment.start_ms,
                "end_timestamp_ms": segment.end_ms,
            }
            for index, segment in enumerate(session.finalized_segments, start=1)
        ],
    }


def finalize_live_transcription(
    session,
    *,
    live_session: LiveTranscriptionSession,
    recording_dir: Path,
) -> LiveTranscriptionSession:
    """Persist a stopped live session through the canonical recording pipeline."""

    if live_session.status == "finalized":
        return live_session
    if not live_session.chunks and not live_session.temp_path:
        raise ValueError("Live session contains no audio chunks")
    if live_session.final_audio_data:
        audio_data = live_session.final_audio_data
    elif live_session.temp_path and Path(live_session.temp_path).exists():
        audio_data = Path(live_session.temp_path).read_bytes()
    else:
        audio_data = b"".join(live_session.chunks)
    if not audio_data:
        raise ValueError("Live session contains empty audio")

    normalized_audio, normalized_media_type, extension = normalize_live_audio(
        audio_data, live_session.media_type.split(";", 1)[0]
    )
    normalized_duration = recording_duration_ms(normalized_audio, normalized_media_type)
    recording = save_recording(
        session,
        recording_dir=recording_dir,
        workspace_id=live_session.workspace_id,
        workspace_name=live_session.workspace_id,
        meeting_id=live_session.meeting_id,
        title=live_session.title,
        started_at=live_session.started_at,
        timezone=live_session.timezone,
        filename=f"{live_session.id}.{extension}",
        media_type=normalized_media_type,
        data=normalized_audio,
        duration_ms=max(normalized_duration or live_session.offset_ms, 1),
        consent_confirmed=live_session.consent_confirmed,
    )
    provider = (
        FixtureTranscriptionProvider()
        if live_session.provider == "fixture"
        else FasterWhisperTranscriptionProvider()
    )
    if live_session.provider == "gemini":
        from .audio import PrecomputedTranscriptionProvider
        from .gemini import GeminiClient, configured_gemini_model

        segments = GeminiClient().transcribe_audio(
            Path(recording.storage_path),
            media_type=recording.media_type,
            model=configured_gemini_model(),
        )
        provider = PrecomputedTranscriptionProvider(segments)
    transcript = transcribe_recording(
        session,
        recording=recording,
        provider=provider,
        model_size=live_session.model_size,
    )
    live_session.recording_id = recording.id
    live_session.transcript_id = transcript.id
    live_session.finalized_segments = [
        TranscribedSegment(
            start_ms=segment.timestamp_ms,
            end_ms=segment.end_timestamp_ms or segment.timestamp_ms,
            text=segment.raw_text,
        )
        for segment in transcript.segments
    ]
    live_session.status = "finalized"
    if live_session.temp_path:
        Path(live_session.temp_path).unlink(missing_ok=True)
    return live_session
