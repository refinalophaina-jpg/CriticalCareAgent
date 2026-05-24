"""Centralized settings via pydantic-settings. Loads from .env."""

from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    llm_provider: Literal["anthropic", "openai", "gemini"] = "anthropic"
    llm_model_override: str | None = None

    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    gemini_api_key: str | None = None

    antigravity_url: str = "http://antigravity.local:8080"
    antigravity_api_key: str | None = None
    antigravity_timeout_sec: float = 8.0

    reasoning_temperature: float = 0.1
    synthesis_temperature: float = 0.0
    max_retrieval_chunks: int = 5
    debug_show_raw_reasoning: bool = False

    api_key: str = "change-me-before-deploying"
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    enable_audit_log: bool = True
    audit_log_path: str = "data/audit.jsonl"


settings = Settings()
