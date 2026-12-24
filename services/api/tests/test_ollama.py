import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.ollama import OllamaClient, OllamaModel


class _FakeResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return self.payload


def test_ollama_client_discovers_local_models(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.ollama.urlopen",
        lambda request, timeout: _FakeResponse(
            {"models": [{"name": "llama3.2:latest", "size": 1234}]}
        ),
    )

    models = OllamaClient("http://127.0.0.1:11434").list_models()

    assert models == [OllamaModel(name="llama3.2:latest", size=1234)]


def test_model_routes_report_installed_models(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("MEETFLOW_MODEL_PROVIDER", "ollama")
    monkeypatch.setattr(
        "app.main.OllamaClient",
        lambda: type(
            "FakeClient",
            (),
            {"list_models": lambda self: [OllamaModel("qwen2.5:latest", 99)]},
        )(),
    )
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'routes.db'}", seed_demo=True)
    )

    models = client.get("/api/v1/models/ollama")
    status = client.get("/api/v1/models/status")

    assert models.status_code == 200
    assert models.json()["available"] is True
    assert models.json()["models"][0]["name"] == "qwen2.5:latest"
    assert status.json()["provider"] == "ollama"
    assert status.json()["selected_model"] == "qwen2.5:latest"
    client.close()


def test_model_routes_report_unavailable_ollama(monkeypatch, tmp_path: Path) -> None:
    from app.ollama import OllamaError

    monkeypatch.setenv("MEETFLOW_MODEL_PROVIDER", "ollama")
    monkeypatch.setattr(
        "app.main.OllamaClient",
        lambda: type(
            "FakeClient",
            (),
            {
                "list_models": lambda self: (_ for _ in ()).throw(
                    OllamaError("connection refused")
                )
            },
        )(),
    )
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'offline.db'}", seed_demo=True)
    )

    response = client.get("/api/v1/models/status")

    assert response.status_code == 200
    assert response.json()["ollama_available"] is False
    assert response.json()["error"] == "connection refused"
    client.close()


def test_fixture_question_mode_does_not_construct_ollama(
    monkeypatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MEETFLOW_MODEL_PROVIDER", "fixture")
    monkeypatch.setattr(
        "app.main.OllamaClient",
        lambda: (_ for _ in ()).throw(AssertionError("Ollama was called")),
    )
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'fixture.db'}", seed_demo=True)
    )

    response = client.post(
        "/api/v1/workspaces/project-alpha/questions",
        json={"question": "What did Anna originally promise?"},
    )

    assert response.status_code == 200
    assert response.json()["answer_status"] == "supported"
    client.close()


def test_ollama_question_uses_grounded_citations(
    monkeypatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MEETFLOW_MODEL_PROVIDER", "ollama")

    class FakeOllama:
        def default_model(self) -> str:
            return "local-test-model"

        def chat(self, *, model: str, messages: list[dict[str, str]]) -> str:
            assert model == "local-test-model"
            assert "alpha-m1-s002" in messages[1]["content"]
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

    monkeypatch.setattr("app.main.OllamaClient", FakeOllama)
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'ollama.db'}", seed_demo=True)
    )

    response = client.post(
        "/api/v1/workspaces/project-alpha/questions",
        json={"question": "What did Anna promise?"},
    )

    assert response.status_code == 200
    assert response.json()["sentences"][0]["evidence_segment_ids"] == [
        "alpha-m1-s002"
    ]
    client.close()


def test_ollama_question_rejects_unknown_citations(
    monkeypatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MEETFLOW_MODEL_PROVIDER", "ollama")

    class FakeOllama:
        def default_model(self) -> str:
            return "local-test-model"

        def chat(self, *, model: str, messages: list[dict[str, str]]) -> str:
            del model, messages
            return json.dumps(
                {
                    "answer_status": "supported",
                    "sentences": [
                        {
                            "text": "Unsupported claim.",
                            "evidence_segment_ids": ["invented-segment"],
                        }
                    ],
                    "limitations": [],
                }
            )

    monkeypatch.setattr("app.main.OllamaClient", FakeOllama)
    client = TestClient(
        create_app(f"sqlite:///{tmp_path / 'ollama.db'}", seed_demo=True)
    )

    response = client.post(
        "/api/v1/workspaces/project-alpha/questions",
        json={"question": "What happened?"},
    )

    assert response.status_code == 200
    assert response.json()["answer_status"] == "insufficient_evidence"
    assert response.json()["sentences"] == []
    client.close()
