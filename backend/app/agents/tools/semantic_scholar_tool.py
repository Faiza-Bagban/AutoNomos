"""Semantic Scholar Graph API search tool — free without a key at a lower rate limit.

https://api.semanticscholar.org/api-docs/graph
"""

import asyncio
import logging

import httpx

from app.agents.tools.exceptions import SemanticScholarError
from app.schemas.state import Paper

logger = logging.getLogger(__name__)

_FIELDS = "title,abstract,authors,url,year,venue,citationCount,externalIds"
_MAX_ATTEMPTS = 2
_DEFAULT_RETRY_AFTER_SECONDS = 2.0
_MAX_RETRY_AFTER_SECONDS = 5.0


async def search_semantic_scholar(
    query: str,
    max_results: int,
    base_url: str,
    api_key: str = "",
) -> list[Paper]:
    headers = {"x-api-key": api_key} if api_key else {}
    params = {"query": query, "limit": max_results, "fields": _FIELDS}

    async with httpx.AsyncClient(timeout=15.0) as client:
        attempt = 0
        response: httpx.Response | None = None

        while True:
            attempt += 1
            try:
                response = await client.get(f"{base_url}/paper/search", params=params, headers=headers)
            except httpx.RequestError as exc:
                raise SemanticScholarError(f"network error: {exc}") from exc

            if response.status_code == 429 and attempt < _MAX_ATTEMPTS:
                retry_after = _DEFAULT_RETRY_AFTER_SECONDS
                try:
                    retry_after = float(response.headers.get("retry-after", retry_after))
                except ValueError:
                    pass
                await asyncio.sleep(min(retry_after, _MAX_RETRY_AFTER_SECONDS))
                continue

            if response.status_code != 200:
                raise SemanticScholarError(
                    f"unexpected status {response.status_code} after {attempt} attempt(s): "
                    f"{response.text[:200]}"
                )

            break

        try:
            payload = response.json()
        except ValueError as exc:
            raise SemanticScholarError(f"malformed JSON response: {exc}") from exc

        return [
            Paper(
                title=(item.get("title") or "").strip(),
                authors=[author.get("name", "") for author in (item.get("authors") or [])],
                abstract=(item.get("abstract") or "").strip(),
                url=item.get("url") or "",
                source="semantic_scholar",
                published=str(item.get("year") or ""),
                venue=item.get("venue") or "",
                doi=(item.get("externalIds") or {}).get("DOI") or "",
                citation_count=item.get("citationCount") or 0,
            )
            for item in (payload.get("data") or [])
        ]
