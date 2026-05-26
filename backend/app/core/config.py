"""Application settings loaded from environment via pydantic-settings.

A single `Settings` object is the only place env vars are read. Anything that
needs configuration imports `get_settings()` so it can be cached and overridden
in tests.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "AstraQuant AI Portfolio Analyzer"
    app_env: str = "development"
    log_level: str = "INFO"

    host: str = "0.0.0.0"
    port: int = 8000

    # LLM provider selection. Switching providers is a config flip; the agent
    # only talks to `BaseLLMProvider`. Groq is the default for speed + cost;
    # OpenAI is the fully-supported alternate.
    llm_provider: Literal["groq", "openai"] = "groq"
    llm_timeout_seconds: int = 30

    groq_api_key: str = Field(default="", description="Groq API key")
    groq_model: str = Field(default="llama-3.3-70b-versatile")

    openai_api_key: str = Field(default="", description="OpenAI API key")
    openai_model: str = Field(default="gpt-4o-mini")

    backend_cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )

    session_ttl_seconds: int = 86_400
    session_janitor_interval_seconds: int = 60

    market_data_cache_dir: str = "app/cache"
    market_data_max_retries: int = 3
    market_data_lookback_days_default: int = 365

    @field_validator("backend_cors_origins", mode="before")
    @classmethod
    def _split_cors(cls, v: object) -> object:
        if isinstance(v, str) and not v.startswith("["):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    @property
    def cache_dir_path(self) -> Path:
        path = Path(self.market_data_cache_dir)
        if not path.is_absolute():
            path = Path(__file__).resolve().parent.parent.parent / self.market_data_cache_dir
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a process-wide cached `Settings` instance."""
    return Settings()
