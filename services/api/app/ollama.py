"""Explicit local Ollama discovery and chat transport."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class OllamaError(RuntimeError):
    """Raised when the local Ollama service cannot fulfill a request."""


@dataclass(frozen=True)
class OllamaModel:
    name: str
    size: int | None = None
    modified_at: str | None = None


def configured_model_provider() -> str:
    return os.getenv("MEETFLOW_MODEL_PROVIDER", "fixture").strip().lower()


def configured_ollama_url() -> str:
    return os.getenv("MEETFLOW_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")


def configured_ollama_model() -> str | None:
    value = os.getenv("MEETFLOW_OLLAMA_MODEL", "").strip()
    return value or None


class OllamaClient:
    """Small standard-library client for the local Ollama HTTP API."""

    def __init__(self, base_url: str | None = None, *, timeout: float = 30.0) -> None:
        self.base_url = (base_url or configured_ollama_url()).rstrip("/")
        self.timeout = timeout

    def list_models(self) -> list[OllamaModel]:
        payload = self._request("GET", "/api/tags")
        models = payload.get("models")
        if not isinstance(models, list):
            raise OllamaError("Ollama returned an invalid model list")
        result: list[OllamaModel] = []
        for item in models:
            if not isinstance(item, dict) or not isinstance(item.get("name"), str):
                continue
            result.append(
                OllamaModel(
                    name=item["name"],
                    size=(
                        item.get("size") if isinstance(item.get("size"), int) else None
                    ),
                    modified_at=(
                        item.get("modified_at")
                        if isinstance(item.get("modified_at"), str)
                        else None
                    ),
                )
            )
        return result

    def default_model(self) -> str:
        configured = configured_ollama_model()
        if configured:
            return configured
        models = self.list_models()
        if not models:
            raise OllamaError("Ollama is running but has no installed models")
        return models[0].name

    def chat(self, *, model: str, messages: list[dict[str, str]]) -> str:
        payload = self._request(
            "POST",
            "/api/chat",
            {
                "model": model,
                "messages": messages,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0},
            },
        )
        message = payload.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise OllamaError("Ollama returned no chat content")
        return message["content"]

    def _request(
        self, method: str, path: str, payload: dict[str, object] | None = None
    ) -> dict[str, object]:
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = Request(
            f"{self.base_url}{path}",
            data=body,
            headers={"Content-Type": "application/json"},
            method=method,
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                raw = response.read().decode("utf-8")
        except (HTTPError, URLError, TimeoutError, OSError) as error:
            raise OllamaError(
                f"Unable to reach Ollama at {self.base_url}: {error}"
            ) from error
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as error:
            raise OllamaError("Ollama returned invalid JSON") from error
        if not isinstance(parsed, dict):
            raise OllamaError("Ollama returned an invalid response")
        return parsed
