"""Replaceable LLM provider interface and Gemini implementation."""

from abc import ABC, abstractmethod
from typing import Any

from app.core.config import Settings, get_settings


class LLMProvider(ABC):
    """Abstract interface for structured LLM extraction and generation."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Return canonical provider identifier."""

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True when required API credentials are present."""

    @abstractmethod
    async def generate_structured(
        self,
        prompt: str,
        response_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Generate structured JSON output from a prompt."""


class GeminiProvider(LLMProvider):
    """Google Gemini provider using the google-genai SDK."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    @property
    def provider_name(self) -> str:
        return "gemini"

    def is_configured(self) -> bool:
        key = self._settings.GEMINI_API_KEY.strip()
        return bool(key and key != "your_gemini_api_key_here")

    async def generate_structured(
        self,
        prompt: str,
        response_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute a bounded Gemini call (implemented in extraction module)."""
        if not self.is_configured():
            raise RuntimeError("GEMINI_API_KEY is not configured.")
        raise NotImplementedError(
            "Structured extraction will be implemented in the extraction module."
        )


def get_llm_provider(settings: Settings | None = None) -> LLMProvider:
    """Factory returning the configured LLMProvider implementation."""
    cfg = settings or get_settings()
    if cfg.LLM_PROVIDER.lower() == "gemini":
        return GeminiProvider(cfg)
    raise ValueError(f"Unsupported LLM_PROVIDER: {cfg.LLM_PROVIDER}")
