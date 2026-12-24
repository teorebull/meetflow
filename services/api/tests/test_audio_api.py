import io
import wave
from pathlib import Path

from fastapi.testclient import TestClient

from app.audio import RemoteTranscriptionProvider, TranscribedSegment
from app.main import create_app
from app.models import (
    RecordingModel,
    SegmentModel,
    TranscriptCorrectionModel,
    TranscriptModel,
)


def _wav_bytes(duration_ms: int = 1000) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(8000)
        wav_file.writeframes(b"\x00\x00" * int(8000 * duration_ms / 1000))
    return buffer.getvalue()


def _upload(client: TestClient, data: bytes, *, consent: bool = True):
    return client.post(
        "/api/v1/workspaces/project-alpha/recordings",
        params={
            "meeting_id": "audio-m1",
            "title": "Authorized audio sample",
            "started_at": "2026-12-10T10:00:00+01:00",
            "timezone": "Europe/Madrid",
            "consent_confirmed": str(consent).lower(),
        },
        headers={"content-type": "audio/wav", "x-filename": "sample.wav"},
        content=data,
    )


def test_audio_import_requires_consent_and_validates_metadata(tmp_path: Path) -> None:
    client = TestClient(
        create_app(
            f"sqlite:///{tmp_path / 'audio.db'}",
            seed_demo=False,
            recording_dir=tmp_path / "recordings",
        )
    )
    data = _wav_bytes()

    refused = _upload(client, data, consent=False)
    accepted = _upload(client, data)

    assert refused.status_code == 422
    assert accepted.status_code == 201
    recording = accepted.json()
    assert recording["media_type"] == "audio/wav"
    assert recording["duration_ms"] == 1000
    assert recording["consent_confirmed"] is True
    assert recording["status"] == "imported"
    assert list((tmp_path / "recordings").glob("recording-*"))
    client.close()


def test_audio_import_and_fixture_transcription_are_idempotent(tmp_path: Path) -> None:
    app = create_app(
        f"sqlite:///{tmp_path / 'audio.db'}",
        seed_demo=False,
        recording_dir=tmp_path / "recordings",
    )
    client = TestClient(app)
    data = _wav_bytes()
    first = _upload(client, data)
    second = _upload(client, data)
    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["id"] == first.json()["id"]

    recording_id = first.json()["id"]
    transcribed = client.post(
        f"/api/v1/workspaces/project-alpha/recordings/{recording_id}/transcribe",
        json={"provider": "fixture"},
    )
    repeated = client.post(
        f"/api/v1/workspaces/project-alpha/recordings/{recording_id}/transcribe",
        json={"provider": "fixture"},
    )

    assert transcribed.status_code == 200
    assert repeated.status_code == 200
    assert transcribed.json()["segments"] == repeated.json()["segments"]
    segment = transcribed.json()["segments"][0]
    assert segment["speaker"] == "Unknown"
    assert segment["timestamp_ms"] == 0
    assert segment["end_timestamp_ms"] == 1000
    with app.state.database.session_factory() as session:
        assert session.query(RecordingModel).count() == 1
        assert session.query(TranscriptModel).count() == 1
    client.close()


def test_gemini_transcription_provider_stores_timestamped_segments(
    monkeypatch, tmp_path: Path
) -> None:
    app = create_app(
        f"sqlite:///{tmp_path / 'gemini-audio.db'}",
        seed_demo=False,
        recording_dir=tmp_path / "recordings",
    )
    client = TestClient(app)
    upload = _upload(client, _wav_bytes())
    recording_id = upload.json()["id"]

    class FakeGemini:
        def __init__(self) -> None:
            pass

        def transcribe_audio(self, path, *, media_type, model):
            assert path.exists()
            assert media_type == "audio/wav"
            assert model == "gemini-transcribe-1"
            return [TranscribedSegment(0, 900, "Gemini transcription")]

    monkeypatch.setattr("app.main.GeminiClient", FakeGemini)
    response = client.post(
        f"/api/v1/workspaces/project-alpha/recordings/{recording_id}/transcribe",
        json={"provider": "gemini", "model": "gemini-transcribe-1"},
    )

    assert response.status_code == 200
    assert response.json()["segments"][0]["raw_text"] == "Gemini transcription"
    assert response.json()["segments"][0]["end_timestamp_ms"] == 900
    client.close()


def test_audio_playback_and_transcript_correction_preserve_original_segment(
    tmp_path: Path,
) -> None:
    app = create_app(
        f"sqlite:///{tmp_path / 'audio.db'}",
        seed_demo=False,
        recording_dir=tmp_path / "recordings",
    )
    client = TestClient(app)
    upload = _upload(client, _wav_bytes())
    recording_id = upload.json()["id"]
    client.post(
        f"/api/v1/workspaces/project-alpha/recordings/{recording_id}/transcribe",
        json={"provider": "fixture"},
    )

    audio = client.get(
        f"/api/v1/workspaces/project-alpha/recordings/{recording_id}/audio"
    )
    transcript = client.get(
        f"/api/v1/workspaces/project-alpha/recordings/{recording_id}/transcript"
    )
    segment_id = transcript.json()["segments"][0]["id"]
    corrected = client.post(
        f"/api/v1/workspaces/project-alpha/recordings/{recording_id}"
        "/transcript/corrections",
        json={
            "segment_id": segment_id,
            "corrected_text": "Corrected local transcription",
            "editor": "local-user",
        },
    )

    assert audio.status_code == 200
    assert audio.content == _wav_bytes()
    assert transcript.status_code == 200
    assert corrected.status_code == 200
    assert corrected.json()["segments"][0]["raw_text"] == (
        "Corrected local transcription"
    )
    with app.state.database.session_factory() as session:
        original = session.get(SegmentModel, segment_id)
        assert original is not None
        assert original.raw_text == "Synthetic local transcription segment"
        assert session.query(TranscriptCorrectionModel).count() == 1
    client.close()


def test_non_wav_requires_duration_metadata(tmp_path: Path) -> None:
    client = TestClient(
        create_app(
            f"sqlite:///{tmp_path / 'audio.db'}",
            seed_demo=False,
            recording_dir=tmp_path / "recordings",
        )
    )
    response = client.post(
        "/api/v1/workspaces/project-alpha/recordings",
        params={
            "meeting_id": "audio-mp3",
            "title": "Audio sample",
            "started_at": "2026-12-10T10:00:00+01:00",
            "timezone": "Europe/Madrid",
            "consent_confirmed": "true",
        },
        headers={"content-type": "audio/mpeg", "x-filename": "sample.mp3"},
        content=b"not-real-mp3",
    )
    assert response.status_code == 422
    client.close()


def test_remote_adapter_is_explicit_and_receives_only_injected_transport(
    tmp_path: Path,
) -> None:
    seen: dict[str, object] = {}

    def generator(path: Path, metadata: dict[str, object]) -> list[TranscribedSegment]:
        seen["path"] = path
        seen["metadata"] = metadata
        return [TranscribedSegment(0, 500, "Authorized remote result")]

    provider = RemoteTranscriptionProvider(generator)
    result = provider.transcribe(tmp_path / "sample.wav", model_size="small")

    assert result[0].text == "Authorized remote result"
    assert seen["path"] == tmp_path / "sample.wav"
    assert seen["metadata"] == {"model_size": "small", "purpose": "transcription"}


def test_retention_and_confirmed_deletion_remove_audio_and_transcript(
    tmp_path: Path,
) -> None:
    app = create_app(
        f"sqlite:///{tmp_path / 'audio.db'}",
        seed_demo=False,
        recording_dir=tmp_path / "recordings",
    )
    client = TestClient(app)
    upload = _upload(client, _wav_bytes())
    recording_id = upload.json()["id"]
    client.post(
        f"/api/v1/workspaces/project-alpha/recordings/{recording_id}/transcribe",
        json={"provider": "fixture"},
    )
    path = next((tmp_path / "recordings").glob("recording-*"))

    retained = client.post(
        f"/api/v1/workspaces/project-alpha/recordings/{recording_id}/retention",
        json={"retention_until": "2027-01-01T00:00:00Z"},
    )
    refused = client.delete(
        f"/api/v1/workspaces/project-alpha/recordings/{recording_id}"
    )
    deleted = client.delete(
        f"/api/v1/workspaces/project-alpha/recordings/{recording_id}",
        params={"confirm": "true"},
    )

    assert retained.status_code == 200
    assert retained.json()["retention_until"].startswith("2027-01-01")
    assert refused.status_code == 400
    assert deleted.status_code == 204
    assert not path.exists()
    with app.state.database.session_factory() as session:
        assert session.query(RecordingModel).count() == 0
        assert session.query(TranscriptModel).count() == 0
    client.close()
