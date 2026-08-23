"""CrossRef works search tool — free, unauthenticated, no API key required.

CrossRef indexes DOI metadata across nearly all publishers, including IEEE and ACM
journals/conferences, so this broadens literature coverage beyond arXiv preprints and
Semantic Scholar without needing IEEE Xplore's registered API key or scraping ACM's
paywalled site (neither of which has a legitimate free, unauthenticated API).

https://api.crossref.org/swagger-ui/index.html
"""

import re

import httpx

from app.agents.tools.exceptions import CrossrefError
from app.schemas.state import Paper

_USER_AGENT = "AutoNomos/1.0 (https://github.com/Faiza-Bagban/AutoNomos)"
_SELECT_FIELDS = (
    "title,author,abstract,DOI,URL,published,container-title,publisher,is-referenced-by-count"
)
_TAG_RE = re.compile(r"<[^>]+>")


def _strip_tags(text: str) -> str:
    """CrossRef abstracts are often wrapped in JATS XML tags (e.g. <jats:p>...</jats:p>)."""
    return _TAG_RE.sub("", text).strip()


def _authors_from(item: dict) -> list[str]:
    names = []
    for author in item.get("author") or []:
        parts = [author.get("given", ""), author.get("family", "")]
        name = " ".join(p for p in parts if p).strip()
        if name:
            names.append(name)
    return names


def _published_from(item: dict) -> str:
    date_parts = (item.get("published") or {}).get("date-parts") or [[]]
    parts = date_parts[0] if date_parts else []
    return "-".join(str(p) for p in parts)


async def search_crossref(query: str, max_results: int, base_url: str) -> list[Paper]:
    params = {
        "query": query,
        "rows": max_results,
        "select": _SELECT_FIELDS,
        "filter": "type:journal-article,type:proceedings-article",
    }
    headers = {"User-Agent": _USER_AGENT}

    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            response = await client.get(base_url, params=params, headers=headers)
        except httpx.RequestError as exc:
            raise CrossrefError(f"network error: {exc}") from exc

        if response.status_code != 200:
            raise CrossrefError(
                f"unexpected status {response.status_code}: {response.text[:200]}"
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise CrossrefError(f"malformed JSON response: {exc}") from exc

        items = ((payload.get("message") or {}).get("items")) or []
        papers: list[Paper] = []
        for item in items:
            titles = item.get("title") or []
            if not titles:
                continue
            venue = ((item.get("container-title") or [""])[0]) or ""
            papers.append(
                Paper(
                    title=titles[0].strip(),
                    authors=_authors_from(item),
                    abstract=_strip_tags(item.get("abstract") or ""),
                    url=item.get("URL") or "",
                    source="crossref",
                    published=_published_from(item),
                    venue=venue,
                    doi=item.get("DOI") or "",
                    citation_count=item.get("is-referenced-by-count") or 0,
                )
            )
        return papers
