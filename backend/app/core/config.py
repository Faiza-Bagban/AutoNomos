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

    # --- LLM (local, via Ollama - no API key, no cost) ---
    ollama_base_url: str = "http://localhost:11434"
    # 3b instead of 8b: ~4x faster on CPU-only hardware (measured: ~49s vs ~194s for an
    # Experiment Designer-sized generation) with comparable coherence for this pipeline's
    # structured tasks. Bump back to a larger model via .env if you have a GPU. This is
    # the fallback every per-agent override below defers to when left empty.
    ollama_model: str = "llama3.2:3b"

    # Per-agent overrides (empty string = use ollama_model above). Literature Reviewer
    # benefits most from a bigger model - synthesizing across papers and finding gaps
    # needs more reasoning than the other stages - so if your hardware allows, e.g.
    # LITERATURE_REVIEWER_MODEL=llama3.1:8b. Left empty by default so the whole
    # pipeline still runs on constrained hardware out of the box.
    literature_reviewer_model: str = ""
    experiment_designer_model: str = ""
    code_generator_model: str = ""
    critic_model: str = ""
    writer_model: str = ""

    # --- External research APIs (free, no key required) ---
    arxiv_max_results: int = 10
    semantic_scholar_api_key: str = ""  # optional, raises free-tier rate limit
    semantic_scholar_base_url: str = "https://api.semanticscholar.org/graph/v1"
    crossref_base_url: str = "https://api.crossref.org/works"
    crossref_max_results: int = 10
    openalex_base_url: str = "https://api.openalex.org/works"
    openalex_max_results: int = 10
    # OpenAlex's "polite pool" convention (like CrossRef's User-Agent) - any address
    # works, this default is harmless since OpenAlex (unlike Unpaywall) doesn't
    # validate it's real.
    openalex_mailto: str = "autonomos-project@example.com"

    # Unpaywall per-paper full-text enrichment - opt-in (empty by default, no new
    # *required* config per the zero-cost/zero-new-keys constraint). Unlike every
    # other setting on this page, Unpaywall actively validates this is a real email
    # and rejects placeholder/example addresses with a 422 (confirmed live) - set
    # your own to enable it; leaving it empty just skips this enrichment step.
    unpaywall_base_url: str = "https://api.unpaywall.org/v2"
    unpaywall_email: str = ""

    # IEEE Xplore metadata search - optional, off unless you provide your own free
    # key from developer.ieee.org (registration required, ~200 calls/day free tier).
    # Metadata + abstract only, never full text, on any tier.
    ieee_xplore_base_url: str = "https://ieeexploreapi.ieee.org/api/v1/search/articles"
    ieee_xplore_api_key: str = ""
    ieee_xplore_max_results: int = 10

    # --- Vector store ---
    chroma_persist_dir: str = str(BACKEND_ROOT / "data" / "chroma")

    # --- LangGraph checkpointing ---
    checkpoint_db_path: str = str(BACKEND_ROOT / "data" / "checkpoints.sqlite")

    # How many numbered papers get shown in agent prompts. A SINGLE source of truth
    # used by every format_papers() call site (Literature Reviewer, Experiment
    # Designer, Writer) - they must all agree, or the same [n] would refer to a
    # different paper depending which agent's prompt you're looking at.
    papers_prompt_limit: int = 8

    # --- Literature review + gap analysis (Literature Reviewer agent) ---
    fulltext_max_chars: int = 6000  # per-paper full-text excerpt budget fed into the prompt
    fulltext_fetch_timeout: float = 20.0

    # --- App ---
    cors_origins: list[str] = ["http://localhost:3000"]
    max_critic_iterations: int = 3
    log_level: str = "INFO"

    def model_for(self, agent: str) -> str:
        """Resolves the per-agent model override, falling back to ollama_model."""
        overrides = {
            "literature_reviewer": self.literature_reviewer_model,
            "experiment_designer": self.experiment_designer_model,
            "code_generator": self.code_generator_model,
            "critic": self.critic_model,
            "writer": self.writer_model,
        }
        return overrides.get(agent) or self.ollama_model


@lru_cache
def get_settings() -> Settings:
    return Settings()
