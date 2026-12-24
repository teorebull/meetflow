"""Local recording import and timestamped transcription services."""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import tempfile
import wave
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from datetime import timezone as dt_timezone
from pathlib import Path
from typing import Protocol

from sqlalchemy.orm import Session

from .models import (
    MeetingModel,
    RecordingModel,
    SegmentModel,
    TranscriptModel,
    WorkspaceModel,
)
from .search import rebuild_fts_index

MAX_RECORDING_BYTES = 100 * 1024 * 1024
MAX_RECORDING_DURATION_MS = 2 * 60 * 60 * 1000
ALLOWED_MEDIA_TYPES = {
    "audio/wav",
    "audio/x-wav",
    "audio/mpeg",
    "audio/mp4",
    "audio/ogg",
    "audio/webm",
}


class AudioValidationError(ValueError):
    """Raised when an audio import cannot be safely accepted."""


class TranscriptionError(RuntimeError):
    """Raised when local transcription cannot be completed."""


@dataclass(frozen=True)
class TranscribedSegment:
    start_ms: int
    end_ms: int
    text: str
    speaker: str | None = None


class LocalTranscriptionProvider(Protocol):
    def transcribe(
        self, audio_path: Path, *, model_size: str = "tiny"
    ) -> list[TranscribedSegment]:
        """Transcribe a local file without mutating the database."""


class LiveTranscriptionProvider(Protocol):
    def transcribe_chunk(
        self,
        audio_data: bytes,
        *,
        media_type: str,
        offset_ms: int,
        model_size: str = "tiny",
    ) -> list[TranscribedSegment]:
        """Transcribe one provisional microphone chunk without persistence."""


class FixtureTranscriptionProvider:
    """Deterministic local provider used without model downloads or network calls."""

    def transcribe(
        self, audio_path: Path, *, model_size: str = "tiny"
    ) -> list[TranscribedSegment]:
        del model_size
        if not audio_path.exists():
            raise TranscriptionError("Recording file is missing")
        return [
            TranscribedSegment(
                start_ms=0,
                end_ms=1000,
                text="Synthetic local transcription segment",
            )
        ]


class FixtureLiveTranscriptionProvider:
    """Deterministic live provider used without model downloads or network calls."""

    def transcribe_chunk(
        self,
        audio_data: bytes,
        *,
        media_type: str,
        offset_ms: int,
        model_size: str = "tiny",
    ) -> list[TranscribedSegment]:
        del media_type, model_size
        if not audio_data:
            return []
        return [
            TranscribedSegment(
                start_ms=offset_ms,
                end_ms=offset_ms + 2000,
                text="Synthetic live transcription segment",
            )
        ]


class FasterWhisperLiveTranscriptionProvider:
    """Optional local adapter for provisional microphone chunks."""

    def transcribe_chunk(
        self,
        audio_data: bytes,
        *,
        media_type: str,
        offset_ms: int,
        model_size: str = "tiny",
    ) -> list[TranscribedSegment]:
        import tempfile

        suffix = ".webm" if "webm" in media_type else ".audio"
        with tempfile.NamedTemporaryFile(suffix=suffix) as temporary:
            temporary.write(audio_data)
            temporary.flush()
            segments = FasterWhisperTranscriptionProvider().transcribe(
                Path(temporary.name), model_size=model_size
            )
        return [
            TranscribedSegment(
                start_ms=segment.start_ms + offset_ms,
                end_ms=segment.end_ms + offset_ms,
                text=segment.text,
                speaker=segment.speaker,
            )
            for segment in segments
        ]


class PrecomputedTranscriptionProvider:
    """Provider bridge for segments already returned by a remote adapter."""

    def __init__(self, segments: list[TranscribedSegment]) -> None:
        self._segments = segments

    def transcribe(
        self, audio_path: Path, *, model_size: str = "tiny"
    ) -> list[TranscribedSegment]:
        del model_size
        if not audio_path.exists():
            raise TranscriptionError("Recording file is missing")
        return self._segments


class FasterWhisperTranscriptionProvider:
    """Optional CPU-local faster-whisper adapter, loaded only when selected."""

    def transcribe(
        self, audio_path: Path, *, model_size: str = "tiny"
    ) -> list[TranscribedSegment]:
        try:
            from faster_whisper import WhisperModel
        except ImportError as error:
            raise TranscriptionError(
                "faster-whisper is not installed; use fixture or install the "
                "optional local audio dependency"
            ) from error

        model = WhisperModel(model_size, device="cpu", compute_type="int8")
        segments, _info = model.transcribe(str(audio_path))
        return [
            TranscribedSegment(
                start_ms=max(0, int(segment.start * 1000)),
                end_ms=max(0, int(segment.end * 1000)),
                text=segment.text.strip(),
            )
            for segment in segments
            if segment.text.strip()
        ]


RemoteTranscriptionGenerator = Callable[
    [Path, Mapping[str, object]], list[TranscribedSegment]
]


class RemoteTranscriptionProvider:
    """Explicit adapter boundary for a user-supplied transcription API call.

    MeetFlow does not provide credentials or call a remote service by default.
    The caller must inject the transport after obtaining user authorization.
    """

    def __init__(self, generator: RemoteTranscriptionGenerator) -> None:
        self._generator = generator

    def transcribe(
        self, audio_path: Path, *, model_size: str = "tiny"
    ) -> list[TranscribedSegment]:
        segments = self._generator(
            audio_path, {"model_size": model_size, "purpose": "transcription"}
        )
        if not segments:
            raise TranscriptionError("Remote transcription produced no segments")
        return segments


def recording_duration_ms(data: bytes, media_type: str) -> int | None:
    """Read duration from WAV bytes; other formats require supplied metadata."""

    if media_type not in {"audio/wav", "audio/x-wav"}:
        return None
    try:
        import io

        with wave.open(io.BytesIO(data), "rb") as wav_file:
            frame_rate = wav_file.getframerate()
            if frame_rate <= 0:
                return None
            return int(wav_file.getnframes() * 1000 / frame_rate)
    except (wave.Error, EOFError):
        return None


def normalize_live_audio(data: bytes, media_type: str) -> tuple[bytes, str, str]:
    """Normalize browser live audio into a playable local WAV when possible.

    Chromium can emit a WebM/Opus blob whose final packet is malformed when a
    recorder is stopped immediately after another recorder on the same stream.
    FFmpeg safely decodes the valid portion and writes a self-contained WAV,
    which gives browsers a reliable seekable recording instead of persisting a
    corrupt WebM container.
    """

    if media_type != "audio/webm" or not data.startswith(b"\x1a\x45\xdf\xa3"):
        return data, media_type, "webm" if media_type == "audio/webm" else "audio"
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise AudioValidationError(
            "ffmpeg is required to normalize the live WebM recording"
        )
    with tempfile.TemporaryDirectory(prefix="meetflow-live-") as temporary_dir:
        source = Path(temporary_dir) / "source.webm"
        target = Path(temporary_dir) / "normalized.wav"
        source.write_bytes(data)
        result = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-v",
                "error",
                "-i",
                str(source),
                "-vn",
                "-acodec",
                "pcm_s16le",
                "-ar",
                "48000",
                "-ac",
                "1",
                str(target),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0 or not target.exists() or target.stat().st_size <= 44:
            detail = result.stderr.strip() or "unknown ffmpeg error"
            raise AudioValidationError(f"Unable to normalize live audio: {detail}")
        return target.read_bytes(), "audio/wav", "wav"
def _safe_filename(filename: str) -> str:
    name = Path(filename).name
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", name)
    return safe[:255] or "recording.audio"


def save_recording(
    session: Session,
    *,
    recording_dir: Path,
    workspace_id: str,
    workspace_name: str,
    meeting_id: str,
    title: str,
    started_at: datetime,
    timezone: str,
    filename: str,
    media_type: str,
    data: bytes,
    duration_ms: int,
    consent_confirmed: bool,
) -> RecordingModel:
    """Persist audio metadata and bytes with replay-safe content identity."""

    if not consent_confirmed:
        raise AudioValidationError("Explicit recording consent is required")
    if media_type not in ALLOWED_MEDIA_TYPES:
        raise AudioValidationError(f"Unsupported audio type: {media_type}")
    if not data:
        raise AudioValidationError("Recording must not be empty")
    if len(data) > MAX_RECORDING_BYTES:
        raise AudioValidationError("Recording exceeds the 100 MB size limit")
    if duration_ms <= 0 or duration_ms > MAX_RECORDING_DURATION_MS:
        raise AudioValidationError(
            "Recording duration must be between 1 ms and 2 hours"
        )

    workspace = session.get(WorkspaceModel, workspace_id)
    if workspace is None:
        workspace = WorkspaceModel(id=workspace_id, name=workspace_name)
        session.add(workspace)
    meeting = session.get(MeetingModel, meeting_id)
    if meeting is None:
        meeting = MeetingModel(
            id=meeting_id,
            workspace_id=workspace_id,
            title=title,
            started_at=started_at,
            timezone=timezone,
        )
        session.add(meeting)
    elif meeting.workspace_id != workspace_id:
        raise AudioValidationError("Meeting belongs to another workspace")

    content_hash = hashlib.sha256(data).hexdigest()
    recording_id = f"recording-{content_hash[:20]}"
    existing = session.get(RecordingModel, recording_id)
    if existing is not None:
        if existing.workspace_id != workspace_id:
            raise AudioValidationError("Recording belongs to another workspace")
        return existing

    recording_dir.mkdir(parents=True, exist_ok=True)
    stored_path = recording_dir / f"{recording_id}-{_safe_filename(filename)}"
    stored_path.write_bytes(data)
    recording = RecordingModel(
        id=recording_id,
        workspace_id=workspace_id,
        meeting_id=meeting_id,
        original_filename=_safe_filename(filename),
        media_type=media_type,
        size_bytes=len(data),
        duration_ms=duration_ms,
        content_sha256=content_hash,
        storage_path=str(stored_path),
        consent_confirmed=True,
        status="imported",
        created_at=datetime.now(dt_timezone.utc),
    )
    session.add(recording)
    session.flush()
    return recording


def transcribe_recording(
    session: Session,
    *,
    recording: RecordingModel,
    provider: LocalTranscriptionProvider,
    model_size: str,
) -> TranscriptModel:
    """Create one timestamped audio transcript, preserving unknown speakers."""

    transcript_id = f"{recording.id}:transcript:v1"
    existing = session.get(TranscriptModel, transcript_id)
    if existing is not None:
        return existing
    segments = provider.transcribe(Path(recording.storage_path), model_size=model_size)
    if not segments:
        raise TranscriptionError("Transcription produced no text segments")
    if any(
        segment.start_ms < 0
        or segment.end_ms < segment.start_ms
        or not segment.text.strip()
        for segment in segments
    ):
        raise TranscriptionError("Transcription returned invalid timestamped segments")

    raw_text = "\n".join(
        f"[{segment.start_ms}] {segment.text.strip()}" for segment in segments
    )
    transcript = TranscriptModel(
        id=transcript_id,
        meeting_id=recording.meeting_id,
        source_hash=hashlib.sha256(raw_text.encode("utf-8")).hexdigest(),
        version=1,
        source_type="audio",
        raw_text=raw_text,
    )
    session.add(transcript)
    for index, segment in enumerate(segments, start=1):
        session.add(
            SegmentModel(
                id=f"{recording.meeting_id}-audio-s{index:03d}",
                transcript_id=transcript_id,
                speaker_person_id=None,
                raw_text=segment.text.strip(),
                line_number=index,
                timestamp_ms=segment.start_ms,
                end_timestamp_ms=segment.end_ms,
            )
        )
    recording.status = "transcribed"
    session.flush()
    rebuild_fts_index(session)
    return transcript
