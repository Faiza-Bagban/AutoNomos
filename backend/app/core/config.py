"""Application settings loaded from environment variables / .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- LLM ---
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-6"

    # --- External research APIs (free, no key required) ---
    arxiv_max_results: int = 10
    semantic_scholar_api_key: str = ""  # optional, raises free-tier rate limit
    semantic_scholar_base_url: str = "https://api.semanticscholar.org/graph/v1"

    # --- Vector store ---
    chroma_persist_dir: str = str(BACKEND_ROOT / "data" / "chroma")

    # --- LangGraph checkpointing ---
    checkpoint_db_path: str = str(BACKEND_ROOT / "data" / "checkpoints.sqlite")

    # --- App ---
    cors_origins: list[str] = ["http://localhost:3000"]
    max_critic_iterations: int = 3
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
