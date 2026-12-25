import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from app.audio import TranscribedSegment
from app.main import create_app
from app.models import RecordingModel, TranscriptModel


def test_live_session_requires_explicit_consent(tmp_path: Path) -> None:
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'live.db'}", seed_demo=True)
    )

    response = client.post(
        "/api/v1/workspaces/project-alpha/live-transcriptions",
        json={
            "title": "Live test",
            "started_at": datetime.now(timezone.utc).isoformat(),
            "timezone": "UTC",
            "consent_confirmed": False,
        },
    )

    assert response.status_code == 422
    client.close()


def test_fixture_live_session_streams_provisional_segments_and_lifecycle(
    tmp_path: Path,
) -> None:
    app = create_app(
        f"sqlite:///{tmp_path / 'live.db'}",
        seed_demo=True,
        recording_dir=tmp_path / "recordings",
    )
    client = TestClient(app)
    started = client.post(
        "/api/v1/workspaces/project-alpha/live-transcriptions",
        json={
            "title": "Live test",
            "started_at": datetime.now(timezone.utc).isoformat(),
            "timezone": "UTC",
            "consent_confirmed": True,
            "provider": "fixture",
        },
    )
    assert started.status_code == 201
    session = started.json()

    with client.websocket_connect(
        f"/api/v1/workspaces/project-alpha/live-transcriptions/"
        f"{session['id']}/stream"
    ) as websocket:
        websocket.send_text(
            '{"type":"configure","media_type":"audio/webm;codecs=opus"}'
        )
        configured = websocket.receive_json()
        assert configured["status"] == "recording"
        websocket.send_bytes(b"synthetic-audio-chunk")
        update = websocket.receive_json()
        assert update["provisional_segments"][0]["raw_text"] == (
            "Synthetic live transcription segment"
        )
        assert update["provisional_segments"][0]["timestamp_ms"] == 0
        websocket.send_text('{"type":"pause"}')
        assert websocket.receive_json()["status"] == "paused"
        websocket.send_text(
            '{"type":"final_audio","media_type":"audio/webm;codecs=opus"}'
        )
        websocket.send_bytes(b"complete-playable-recording")
        websocket.send_text('{"type":"stop"}')
        stopped = websocket.receive_json()
        assert stopped["status"] == "finalized"
        assert stopped["recording_id"]
        assert stopped["transcript_id"]

    persisted = client.get(
        f"/api/v1/workspaces/project-alpha/live-transcriptions/{session['id']}"
    )
    assert persisted.status_code == 200
    assert persisted.json()["status"] == "finalized"
    with app.state.database.session_factory() as db_session:
        assert db_session.query(RecordingModel).count() == 1
        assert (
            db_session.query(TranscriptModel)
            .filter_by(source_type="audio")
            .count()
            == 1
        )
        recording = db_session.query(RecordingModel).one()
        assert Path(recording.storage_path).read_bytes() == (
            b"complete-playable-recording"
        )
    client.close()


def test_live_finalization_uses_configured_gemini_transcription(
    monkeypatch, tmp_path: Path
) -> None:
    class FakeGeminiClient:
        def __init__(self) -> None:
            pass

        def transcribe_audio(self, path, *, media_type, model):
            assert path.exists()
            assert media_type == "audio/webm"
            assert model == "gemini-3.5-flash-lite"
            return [TranscribedSegment(0, 1200, "Actual spoken words")]

        def chat(self, *, model, messages):
            del model
            request = json.loads(messages[1]["content"])
            segment_id = request["evidence"][0]["id"]
            return json.dumps(
                {
                    "proposals": [
                        {
                            "kind": "commitment",
                            "actor_alias": None,
                            "topic_label": "meeting audio",
                            "action": "Review the recording",
                            "due_date": None,
                            "due_date_is_explicit": False,
                            "source_segment_ids": [
                                segment_id
                            ],
                            "reason_status": "unknown",
                            "reason_text": None,
                            "proposed_update_of": None,
                            "model_confidence": 0.5,
                            "review_state": "proposed",
                        }
                    ]
                }
            )

    monkeypatch.setattr("app.gemini.GeminiClient", FakeGeminiClient)
    monkeypatch.setattr("app.main.GeminiClient", FakeGeminiClient)
    monkeypatch.setenv("MEETFLOW_GEMINI_MODEL", "gemini-3.5-flash-lite")
    app = create_app(
        f"sqlite:///{tmp_path / 'gemini-live.db'}",
        seed_demo=True,
        recording_dir=tmp_path / "recordings",
    )
    client = TestClient(app)
    started = client.post(
        "/api/v1/workspaces/project-alpha/live-transcriptions",
        json={
            "title": "Gemini live test",
            "started_at": datetime.now(timezone.utc).isoformat(),
            "timezone": "UTC",
            "consent_confirmed": True,
        },
    )
    assert started.status_code == 201
    live_id = started.json()["id"]
    with client.websocket_connect(
        f"/api/v1/workspaces/project-alpha/live-transcriptions/{live_id}/stream"
    ) as websocket:
        websocket.send_text('{"type":"final_audio","media_type":"audio/webm"}')
        websocket.send_bytes(b"complete-live-audio")
        websocket.send_text('{"type":"stop"}')
        finalized = websocket.receive_json()

    assert finalized["status"] == "finalized"
    assert finalized["finalized_segments"][0]["raw_text"] == "Actual spoken words"
    assert finalized["extraction_status"] == "completed"
    assert finalized["extraction_run_id"]
    proposals = client.get(
        "/api/v1/workspaces/project-alpha/proposals"
    )
    assert proposals.status_code == 200
    assert any(
        proposal["action"] == "Review the recording"
        for proposal in proposals.json()["proposals"]
    )
    client.close()
