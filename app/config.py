"""Runtime configuration loaded from environment variables.

The agent is designed to run without any paid credentials. When an LLM
provider is configured it is used for planning and drafting; otherwise the
agent degrades to a deterministic fallback so the service always works.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


def _env(key: str, default: str = "") -> str:
    return os.environ.get(key, default).strip()


@dataclass(frozen=True)
class Settings:
    # "groq", "ollama", or "" to force the deterministic fallback.
    provider: str = _env("LLM_PROVIDER", "groq").lower()

    groq_api_key: str = _env("GROQ_API_KEY")
    groq_model: str = _env("GROQ_MODEL", "llama-3.3-70b-versatile")
    groq_base_url: str = _env("GROQ_BASE_URL", "https://api.groq.com/openai/v1")

    ollama_model: str = _env("OLLAMA_MODEL", "llama3.1")
    ollama_base_url: str = _env("OLLAMA_BASE_URL", "http://localhost:11434/v1")

    # Retry / fallback tuning for the LLM client.
    max_retries: int = int(_env("LLM_MAX_RETRIES", "3"))
    request_timeout: float = float(_env("LLM_TIMEOUT", "45"))

    max_request_chars: int = int(_env("MAX_REQUEST_CHARS", "4000"))

    @property
    def llm_available(self) -> bool:
        if self.provider == "groq":
            return bool(self.groq_api_key)
        if self.provider == "ollama":
            return True
        return False

    def endpoint(self) -> tuple[str, str, dict[str, str]]:
        """Return (base_url, model, headers) for the active provider."""
        if self.provider == "ollama":
            return self.ollama_base_url, self.ollama_model, {}
        headers = {"Authorization": f"Bearer {self.groq_api_key}"}
        return self.groq_base_url, self.groq_model, headers


settings = Settings()
