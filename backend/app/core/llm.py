"""Shared local LLM client wrapper (Ollama) used by every agent node.

Ollama runs entirely locally - no API key, no per-token cost, no rate limits.
Retries only on transient connection errors (e.g. the server still starting up);
fails fast on a missing model or a malformed response, since retrying either
one won't help.
"""

import asyncio
import logging

import ollama

logger = logging.getLogger(__name__)

_MAX_ATTEMPTS = 2
_RETRY_BACKOFF_SECONDS = 1.5


class LLMError(Exception):
    """Raised when a local LLM call fails (after retries, where applicable)."""


async def call_llm(
    *,
    base_url: str,
    model: str,
    system: str,
    prompt: str,
    max_tokens: int = 4096,
    temperature: float = 0.4,
    json_mode: bool = False,
) -> str:
    client = ollama.AsyncClient(host=base_url)
    last_exc: Exception | None = None

    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            response = await client.chat(
                model=model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                options={"temperature": temperature, "num_predict": max_tokens},
                # Ollama's constrained JSON decoding - local models follow strict
                # formatting instructions less reliably than a hosted frontier model,
                # so this matters more here than it would calling e.g. the Claude API.
                format="json" if json_mode else "",
            )
        except ConnectionError as exc:
            last_exc = exc
            logger.warning(
                "Ollama connection failed (attempt %d/%d): %s", attempt, _MAX_ATTEMPTS, exc
            )
            if attempt < _MAX_ATTEMPTS:
                await asyncio.sleep(_RETRY_BACKOFF_SECONDS)
                continue
            raise LLMError(
                f"Could not reach Ollama at {base_url}. Is it running? (`ollama serve`)"
            ) from exc
        except ollama.ResponseError as exc:
            if exc.status_code == 404:
                raise LLMError(
                    f"Model '{model}' is not pulled in Ollama. Run: ollama pull {model}"
                ) from exc
            raise LLMError(f"Ollama error ({exc.status_code}): {exc}") from exc
        else:
            text = (response.message.content or "").strip()
            if not text:
                raise LLMError("Ollama returned an empty response")
            return text

    raise LLMError(f"Ollama call failed after {_MAX_ATTEMPTS} attempts: {last_exc}") from last_exc


async def is_ollama_reachable(base_url: str) -> bool:
    """Lightweight liveness check for the health endpoint - Ollama has no API key to
    validate, so "configured" isn't meaningful; what matters is whether the local
    server actually responds.
    """
    try:
        await ollama.AsyncClient(host=base_url).list()
    except Exception:  # noqa: BLE001 - any failure just means "not reachable"
        return False
    return True
