"""Explicit Google Gemini API transport for remote model testing."""

from __future__ import annotations

import base64
import json
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


class GeminiError(RuntimeError):
    """Raised when Gemini cannot fulfill a request safely."""


@dataclass(frozen=True)
class GeminiModel:
    name: str


def configured_gemini_api_key() -> str | None:
    value = os.getenv("GOOGLE_API_KEY", "").strip()
    return value or None


def configured_gemini_model() -> str:
    return os.getenv("MEETFLOW_GEMINI_MODEL", "gemini-3.5-flash-lite").strip()


def configured_gemini_transcription_model() -> str:
    return os.getenv(
        "MEETFLOW_GEMINI_TRANSCRIPTION_MODEL", "gemini-transcribe-1"
    ).strip()


def remote_inference_allowed() -> bool:
    return (
        os.getenv("MEETFLOW_ALLOW_REMOTE_INFERENCE", "false").strip().lower()
        == "true"
    )


class GeminiClient:
    """Small standard-library client for Google's Gemini Developer API."""

    def __init__(
        self,
        api_key: str | None = None,
        *,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        timeout: float = 30.0,
    ) -> None:
        self.api_key = api_key or configured_gemini_api_key()
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        if not self.api_key:
            raise GeminiError("GOOGLE_API_KEY is not configured")
        if not remote_inference_allowed():
            raise GeminiError(
                "Remote inference is disabled; set MEETFLOW_ALLOW_REMOTE_INFERENCE=true"
            )

    def list_models(self) -> list[GeminiModel]:
        payload = self._request("GET", "/models")
        models = payload.get("models")
        if not isinstance(models, list):
            raise GeminiError("Gemini returned an invalid model list")
        result: list[GeminiModel] = []
        for item in models:
            if not isinstance(item, dict):
                continue
            name = item.get("name")
            methods = item.get("supportedGenerationMethods")
            if (
                isinstance(name, str)
                and isinstance(methods, list)
                and "generateContent" in methods
            ):
                result.append(GeminiModel(name.removeprefix("models/")))
        return result

    def chat(self, *, model: str, messages: list[dict[str, str]]) -> str:
        system = "\n\n".join(
            message["content"] for message in messages if message["role"] == "system"
        )
        contents = [
            {
                "role": "user" if message["role"] == "user" else "model",
                "parts": [{"text": message["content"]}],
            }
            for message in messages
            if message["role"] != "system"
        ]
        payload: dict[str, object] = {
            "contents": contents,
            "generationConfig": {
                "temperature": 0,
                "responseMimeType": "application/json",
            },
        }
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        response = self._request(
            "POST",
            f"/models/{quote(model, safe='')}:generateContent",
            payload,
        )
        candidates = response.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise GeminiError("Gemini returned no candidates")
        content = candidates[0].get("content")
        if not isinstance(content, dict):
            raise GeminiError("Gemini returned no content")
        parts = content.get("parts")
        if not isinstance(parts, list):
            raise GeminiError("Gemini returned no content parts")
        text = "".join(
            part["text"]
            for part in parts
            if isinstance(part, dict) and isinstance(part.get("text"), str)
        )
        if not text:
            raise GeminiError("Gemini returned no text content")
        return text

    def transcribe_audio(
        self,
        audio_path: Path,
        *,
        media_type: str,
        model: str | None = None,
    ) -> list[object]:
        """Transcribe audio into validated timestamped TranscribedSegment objects."""

        from .audio import TranscribedSegment

        encoded_audio = base64.b64encode(audio_path.read_bytes()).decode("ascii")
        payload = {
            "model": model or configured_gemini_transcription_model(),
            "input": [
                {
                    "type": "text",
                    "text": (
                        "Transcribe this meeting recording. Return only JSON with a "
                        "segments array. Each segment must contain start_ms, end_ms, "
                        "and text. Use integer milliseconds. Do not identify speakers "
                        "unless the audio explicitly provides reliable names."
                    ),
                },
                {
                    "type": "audio",
                    "data": encoded_audio,
                    "mime_type": media_type,
                },
            ],
            "response_format": {
                "type": "text",
                "mime_type": "application/json",
                "schema": {
                    "type": "object",
                    "properties": {
                        "segments": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "start_ms": {"type": "integer"},
                                    "end_ms": {"type": "integer"},
                                    "text": {"type": "string"},
                                    "speaker": {"type": "string"},
                                },
                                "required": ["start_ms", "end_ms", "text"],
                            },
                        }
                    },
                    "required": ["segments"],
                },
            },
        }
        response = self._request(
            "POST", "/interactions", payload
        )
        raw_text = self._interaction_text(response)
        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError as error:
            raise GeminiError("Gemini returned invalid transcription JSON") from error
        raw_segments = parsed.get("segments") if isinstance(parsed, dict) else None
        if not isinstance(raw_segments, list) or not raw_segments:
            raise GeminiError("Gemini returned no transcription segments")
        result: list[object] = []
        for index, item in enumerate(raw_segments):
            if not isinstance(item, dict):
                raise GeminiError(f"Gemini transcription segment {index} is invalid")
            start_ms = item.get("start_ms")
            end_ms = item.get("end_ms")
            text = item.get("text")
            if (
                not isinstance(start_ms, int)
                or not isinstance(end_ms, int)
                or not isinstance(text, str)
                or not text.strip()
                or start_ms < 0
                or end_ms < start_ms
            ):
                raise GeminiError(f"Gemini transcription segment {index} is invalid")
            speaker = item.get("speaker")
            result.append(
                TranscribedSegment(
                    start_ms=start_ms,
                    end_ms=end_ms,
                    text=text.strip(),
                    speaker=speaker if isinstance(speaker, str) else None,
                )
            )
        return result

    @staticmethod
    def _candidate_text(response: dict[str, object]) -> str:
        candidates = response.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise GeminiError("Gemini returned no candidates")
        content = candidates[0].get("content")
        if not isinstance(content, dict):
            raise GeminiError("Gemini returned no content")
        parts = content.get("parts")
        if not isinstance(parts, list):
            raise GeminiError("Gemini returned no content parts")
        text = "".join(
            part["text"]
            for part in parts
            if isinstance(part, dict) and isinstance(part.get("text"), str)
        )
        if not text:
            raise GeminiError("Gemini returned no text content")
        return text

    @staticmethod
    def _interaction_text(response: dict[str, object]) -> str:
        steps = response.get("steps")
        if not isinstance(steps, list):
            raise GeminiError("Gemini interaction returned no steps")
        text_parts: list[str] = []
        for step in steps:
            if not isinstance(step, dict):
                continue
            content = step.get("content")
            if not isinstance(content, list):
                continue
            text_parts.extend(
                item["text"]
                for item in content
                if isinstance(item, dict) and isinstance(item.get("text"), str)
            )
        text = "".join(text_parts)
        if not text:
            raise GeminiError("Gemini interaction returned no text content")
        return text

    def _request(
        self, method: str, path: str, payload: dict[str, object] | None = None
    ) -> dict[str, object]:
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = Request(
            f"{self.base_url}{path}",
            data=body,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self.api_key or "",
            },
            method=method,
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                raw = response.read().decode("utf-8")
        except HTTPError as error:
            try:
                detail = error.read().decode("utf-8")
            except OSError:
                detail = str(error)
            raise GeminiError(
                f"Gemini API error {error.code}: {detail}"
            ) from error
        except (URLError, TimeoutError, OSError) as error:
            raise GeminiError(f"Unable to reach Gemini: {error}") from error
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as error:
            raise GeminiError("Gemini returned invalid JSON") from error
        if not isinstance(parsed, dict):
            raise GeminiError("Gemini returned an invalid response")
        return parsed
