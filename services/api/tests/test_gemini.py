import asyncio
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.gemini import GeminiClient, GeminiModel
from app.gemini_extraction import GeminiExtractionProvider
from app.ingestion import parse_transcript
from app.main import create_app


class _FakeResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return self.payload


def test_gemini_lists_generate_content_models(monkeypatch) -> None:
    monkeypatch.setenv("GOOGLE_API_KEY", "placeholder-key")
    monkeypatch.setenv("MEETFLOW_ALLOW_REMOTE_INFERENCE", "true")
    monkeypatch.setattr(
        "app.gemini.urlopen",
        lambda request, timeout: _FakeResponse(
            {
                "models": [
                    {
                        "name": "models/gemini-3.5-flash-lite",
                        "supportedGenerationMethods": ["generateContent"],
                    },
                    {"name": "models/embedding", "supportedGenerationMethods": []},
                ]
            }
        ),
    )

    models = GeminiClient().list_models()

    assert models == [GeminiModel("gemini-3.5-flash-lite")]


def test_gemini_chat_parses_generate_content_response(monkeypatch) -> None:
    monkeypatch.setenv("GOOGLE_API_KEY", "placeholder-key")
    monkeypatch.setenv("MEETFLOW_ALLOW_REMOTE_INFERENCE", "true")
    monkeypatch.setattr(
        "app.gemini.urlopen",
        lambda request, timeout: _FakeResponse(
            {
                "candidates": [
                    {"content": {"parts": [{"text": '{"answer_status":"supported"}'}]}}
                ]
            }
        ),
    )

    result = GeminiClient().chat(
        model="gemini-3.5-flash-lite",
        messages=[
            {"role": "system", "content": "Return JSON."},
            {"role": "user", "content": "Answer this."},
        ],
    )

    assert result == '{"answer_status":"supported"}'


def test_gemini_transcription_parses_timestamped_segments(
    monkeypatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("GOOGLE_API_KEY", "placeholder-key")
    monkeypatch.setenv("MEETFLOW_ALLOW_REMOTE_INFERENCE", "true")
    audio_path = tmp_path / "sample.wav"
    audio_path.write_bytes(b"audio")
    monkeypatch.setattr(
        "app.gemini.urlopen",
        lambda request, timeout: _FakeResponse(
            {
                "steps": [
                    {
                        "type": "model_output",
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(
                                    {
                                        "segments": [
                                            {
                                                "start_ms": 0,
                                                "end_ms": 1200,
                                                "text": "Hello from the meeting.",
                                            }
                                        ]
                                    }
                                ),
                            }
                        ],
                    }
                ]
            }
        ),
    )

    segments = GeminiClient().transcribe_audio(
        audio_path,
        media_type="audio/wav",
    )

    assert segments[0].start_ms == 0
    assert segments[0].end_ms == 1200
    assert segments[0].text == "Hello from the meeting."


def test_gemini_question_uses_selected_model_and_citations(
    monkeypatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MEETFLOW_MODEL_PROVIDER", "gemini")
    monkeypatch.setenv("GOOGLE_API_KEY", "placeholder-key")
    monkeypatch.setenv("MEETFLOW_ALLOW_REMOTE_INFERENCE", "true")

    class FakeGemini:
        def chat(self, *, model: str, messages: list[dict[str, str]]) -> str:
            assert model == "selected-gemini-model"
            assert "alpha-m1-s001" in messages[1]["content"]
            return json.dumps(
                {
                    "answer_status": "supported",
                    "sentences": [
                        {
                            "text": "Anna committed to implement API pagination.",
                            "evidence_segment_ids": ["alpha-m1-s002"],
                        }
                    ],
                    "limitations": [],
                }
            )

    monkeypatch.setattr("app.main.GeminiClient", lambda: FakeGemini())
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'gemini.db'}", seed_demo=True)
    )

    response = client.post(
        "/api/v1/workspaces/project-alpha/questions",
        json={
            "question": "What did Anna promise?",
            "provider": "gemini",
            "model": "selected-gemini-model",
        },
    )

    assert response.status_code == 200
    assert response.json()["sentences"][0]["evidence_segment_ids"] == [
        "alpha-m1-s002"
    ]
    client.close()


def test_gemini_extraction_provider_returns_reviewable_proposals() -> None:
    class FakeGemini:
        def chat(self, *, model: str, messages: list[dict[str, str]]) -> str:
            assert model == "gemini-3.5-flash-lite"
            assert "alpha-m1-s001" in messages[1]["content"]
            return json.dumps(
                {
                    "proposals": [
                        {
                            "kind": "commitment",
                            "actor_alias": "Anna",
                            "topic_label": "API pagination",
                            "action": "Implement API pagination",
                            "due_date": "2026-12-04",
                            "due_date_is_explicit": True,
                            "source_segment_ids": ["alpha-m1-s001"],
                            "reason_status": "unknown",
                            "review_state": "proposed",
                        }
                    ]
                }
            )

    segments = parse_transcript(
        "[00:00] Anna: I'll implement pagination by Friday.", "alpha-m1"
    ).segments
    proposals = asyncio.run(
        GeminiExtractionProvider(
            FakeGemini(), model="gemini-3.5-flash-lite"
        ).extract(segments, {"workspace_id": "project-alpha"})
    )

    assert proposals[0].review_state == "proposed"
    assert proposals[0].source_segment_ids == ("alpha-m1-s001",)


def test_gemini_requires_explicit_remote_opt_in(monkeypatch) -> None:
    monkeypatch.setenv("GOOGLE_API_KEY", "placeholder-key")
    monkeypatch.setenv("MEETFLOW_ALLOW_REMOTE_INFERENCE", "false")

    response = None
    try:
        GeminiClient()
    except Exception as error:  # noqa: BLE001 - test asserts the public error boundary
        response = str(error)

    assert response == (
        "Remote inference is disabled; set MEETFLOW_ALLOW_REMOTE_INFERENCE=true"
    )
