"""Thin LLM client with retry, timeout, and graceful fallback.

This is the core of the mandatory engineering improvement: *retry & fallback
logic*. Every call to the model is wrapped so that transient failures (network
blips, rate limits, 5xx) are retried with exponential backoff, and a total
failure raises ``LLMUnavailable`` which the agent catches to switch to a
deterministic planner. The service therefore never hard-fails on the LLM.
"""
from __future__ import annotations

import json
import time
from typing import Any

import httpx

from .config import settings


class LLMUnavailable(RuntimeError):
    """Raised when the model cannot be reached after all retries."""


class LLMClient:
    def __init__(self) -> None:
        self.base_url, self.model, self.headers = settings.endpoint()

    def available(self) -> bool:
        return settings.llm_available

    def chat_json(self, system: str, user: str) -> dict[str, Any]:
        """Return a JSON object from the model, retrying on failure."""
        raw = self._chat(system, user, force_json=True)
        return _extract_json(raw)

    def chat_text(self, system: str, user: str) -> str:
        return self._chat(system, user, force_json=False)

    def _chat(self, system: str, user: str, *, force_json: bool) -> str:
        if not self.available():
            raise LLMUnavailable("no LLM provider configured")

        payload: dict[str, Any] = {
            "model": self.model,
            "temperature": 0.4,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if force_json:
            payload["response_format"] = {"type": "json_object"}

        last_error: Exception | None = None
        for attempt in range(1, settings.max_retries + 1):
            try:
                with httpx.Client(timeout=settings.request_timeout) as client:
                    resp = client.post(
                        f"{self.base_url}/chat/completions",
                        headers={**self.headers, "Content-Type": "application/json"},
                        json=payload,
                    )
                if resp.status_code in (429, 500, 502, 503, 504):
                    raise httpx.HTTPStatusError(
                        f"retryable status {resp.status_code}",
                        request=resp.request,
                        response=resp,
                    )
                resp.raise_for_status()
                return resp.json()["choices"][0]["message"]["content"]
            except Exception as exc:  # noqa: BLE001 - retried below
                last_error = exc
                if attempt < settings.max_retries:
                    time.sleep(min(2 ** attempt * 0.5, 8))

        raise LLMUnavailable(str(last_error))


def _extract_json(raw: str) -> dict[str, Any]:
    """Parse a JSON object, tolerating code fences or surrounding prose."""
    raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    start, end = raw.find("{"), raw.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(raw[start : end + 1])
    raise LLMUnavailable("model did not return valid JSON")
