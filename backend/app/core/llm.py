"""Shared Claude API wrapper used by every agent node.

Retries transient failures (rate limits, connection errors, 5xx) with
backoff; fails fast (no retry) on non-retryable errors like bad requests
or auth failures. Every failure is ultimately raised as `LLMError` so
callers only need to catch one exception type.
"""

import asyncio
import logging

import anthropic

logger = logging.getLogger(__name__)

_RETRYABLE_EXCEPTIONS = (
    anthropic.RateLimitError,
    anthropic.APIConnectionError,
    anthropic.APITimeoutError,
    anthropic.InternalServerError,
)
_MAX_ATTEMPTS = 3
_BASE_BACKOFF_SECONDS = 1.5


class LLMError(Exception):
    """Raised when a Claude call fails (after retries, where applicable)."""


async def call_claude(
    *,
    api_key: str,
    model: str,
    system: str,
    prompt: str,
    max_tokens: int = 4096,
    temperature: float = 0.4,
) -> str:
    if not api_key:
        raise LLMError("ANTHROPIC_API_KEY is not configured")

    client = anthropic.AsyncAnthropic(api_key=api_key)
    last_exc: Exception | None = None

    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            response = await client.messages.create(
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system,
                messages=[{"role": "user", "content": prompt}],
            )
        except _RETRYABLE_EXCEPTIONS as exc:
            last_exc = exc
            logger.warning("Claude call failed (attempt %d/%d): %s", attempt, _MAX_ATTEMPTS, exc)
            if attempt < _MAX_ATTEMPTS:
                await asyncio.sleep(_BASE_BACKOFF_SECONDS * attempt)
                continue
            raise LLMError(f"Claude call failed after {_MAX_ATTEMPTS} attempts: {exc}") from exc
        except anthropic.APIStatusError as exc:
            raise LLMError(f"Claude API error {exc.status_code}: {exc.message}") from exc
        except anthropic.AnthropicError as exc:
            raise LLMError(f"Claude client error: {exc}") from exc
        else:
            text = "".join(block.text for block in response.content if block.type == "text").strip()
            if not text:
                raise LLMError("Claude returned an empty response")
            return text

    raise LLMError(f"Claude call failed after {_MAX_ATTEMPTS} attempts: {last_exc}") from last_exc
