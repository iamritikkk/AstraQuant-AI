"""Provider selection. One singleton per process keyed by `settings.llm_provider`."""

from __future__ import annotations

from functools import lru_cache

from app.core.config import get_settings
from app.core.errors import LLMError
from app.llm.base import BaseLLMProvider


@lru_cache(maxsize=1)
def get_llm_provider() -> BaseLLMProvider:
    """Return the configured LLM provider singleton.

    Reads `settings.llm_provider` at first call and constructs the matching
    concrete provider. The cache means we hold one SDK client per process and
    survive repeated `get_llm_provider()` calls in hot paths (agent nodes).
    """
    settings = get_settings()
    choice = (settings.llm_provider or "").strip().lower()

    if choice == "groq":
        from app.llm.groq import GroqProvider

        return GroqProvider(
            api_key=settings.groq_api_key,
            default_model=settings.groq_model,
            timeout_seconds=settings.llm_timeout_seconds,
        )

    if choice == "openai":
        from app.llm.openai import OpenAIProvider

        return OpenAIProvider(
            api_key=settings.openai_api_key,
            default_model=settings.openai_model,
            timeout_seconds=settings.llm_timeout_seconds,
        )

    raise LLMError(
        f"Unsupported llm_provider '{settings.llm_provider}'. Expected 'groq' or 'openai'.",
    )
