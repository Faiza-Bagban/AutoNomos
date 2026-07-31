"""IEEE Xplore Metadata API search tool — optional, off by default.

Unlike every other tool in this package, this one is NOT live-verified: it requires
a personally-registered free API key from developer.ieee.org that isn't available in
this project's development environment, so this implementation follows IEEE's public
API documentation defensively (permissive `.get()` access everywhere, no assumption
the real response matches exactly) rather than against a confirmed real response. If
you configure IEEE_XPLORE_API_KEY and this breaks, that's why - please report the
actual response shape.

Metadata + abstract only, never full text (IEEE Xplore doesn't offer that via this
API on any tier). Free tier is rate-limited (~200 calls/day per IEEE's docs).

https://developer.ieee.org/docs
"""

import httpx

from app.agents.tools.exceptions import IeeeXploreError
from app.schemas.state import Paper


def _authors_from(item: dict) -> list[str]:
    authors_block = (item.get("authors") or {}).get("authors") or []
    return [a["full_name"] for a in authors_block if a.get("full_name")]


async def search_ieee_xplore(query: str, max_results: int, base_url: str, api_key: str) -> list[Paper]:
    if not api_key:
        return []

    params = {
        "apikey": api_key,
        "querytext": query,
        "max_records": max_results,
        "format": "json",
    }

    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            response = await client.get(base_url, params=params)
        except httpx.RequestError as exc:
            raise IeeeXploreError(f"network error: {exc}") from exc

        if response.status_code != 200:
            raise IeeeXploreError(
                f"unexpected status {response.status_code}: {response.text[:200]}"
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise IeeeXploreError(f"malformed JSON response: {exc}") from exc

        papers: list[Paper] = []
        for item in payload.get("articles") or []:
            title = (item.get("title") or "").strip()
            if not title:
                continue
            papers.append(
                Paper(
                    title=title,
                    authors=_authors_from(item),
                    abstract=(item.get("abstract") or "").strip(),
                    url=item.get("html_url") or item.get("pdf_url") or "",
                    source="ieee_xplore",
                    published=str(item.get("publication_year") or ""),
                    venue=item.get("publication_title") or "",
                    doi=item.get("doi") or "",
                    citation_count=item.get("citing_paper_count") or 0,
                    full_text_status="unavailable",  # metadata/abstract only, never full text
                )
            )
        return papers
