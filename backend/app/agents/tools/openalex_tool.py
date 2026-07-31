"""OpenAlex works search tool — free, unauthenticated, no API key required.

OpenAlex indexes ~250M scholarly works with richer metadata than CrossRef alone:
venue, open-access status/URL, citation counts, and topic concepts. Identifies itself
via a `mailto` query param per OpenAlex's "polite pool" convention (faster, more
reliable responses - not an API key, just good citizenship, same idea as CrossRef's
User-Agent convention).

https://docs.openalex.org/api-entities/works
"""

import httpx

from app.agents.tools.exceptions import OpenAlexError
from app.schemas.state import Paper

_SELECT_FIELDS = (
    "title,doi,publication_year,authorships,primary_location,open_access,"
    "cited_by_count,concepts,abstract_inverted_index"
)
_MAX_CONCEPTS = 5


def _reconstruct_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    """OpenAlex stores abstracts as {word: [positions]} instead of plain text
    (a licensing-driven design choice on their end) - rebuild the original order.
    """
    if not inverted_index:
        return ""
    max_pos = max(pos for positions in inverted_index.values() for pos in positions)
    words: list[str] = [""] * (max_pos + 1)
    for word, positions in inverted_index.items():
        for pos in positions:
            words[pos] = word
    return " ".join(words).strip()


def _authors_from(item: dict) -> list[str]:
    return [
        authorship["author"]["display_name"]
        for authorship in (item.get("authorships") or [])
        if authorship.get("author", {}).get("display_name")
    ]


def _doi_from(item: dict) -> str:
    doi_url = item.get("doi") or ""
    return doi_url.removeprefix("https://doi.org/")


async def search_openalex(query: str, max_results: int, base_url: str, mailto: str) -> list[Paper]:
    params = {
        "search": query,
        "per_page": max_results,
        "select": _SELECT_FIELDS,
        "mailto": mailto,
    }

    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            response = await client.get(base_url, params=params)
        except httpx.RequestError as exc:
            raise OpenAlexError(f"network error: {exc}") from exc

        if response.status_code != 200:
            raise OpenAlexError(f"unexpected status {response.status_code}: {response.text[:200]}")

        try:
            payload = response.json()
        except ValueError as exc:
            raise OpenAlexError(f"malformed JSON response: {exc}") from exc

        papers: list[Paper] = []
        for item in payload.get("results") or []:
            title = (item.get("title") or "").strip()
            if not title:
                continue

            primary_location = item.get("primary_location") or {}
            source = primary_location.get("source") or {}
            open_access = item.get("open_access") or {}
            concepts = [
                c["display_name"] for c in (item.get("concepts") or [])[:_MAX_CONCEPTS] if c.get("display_name")
            ]

            paper = Paper(
                title=title,
                authors=_authors_from(item),
                abstract=_reconstruct_abstract(item.get("abstract_inverted_index")),
                url=primary_location.get("landing_page_url") or "",
                source="openalex",
                published=str(item.get("publication_year") or ""),
                venue=source.get("display_name") or "",
                doi=_doi_from(item),
                citation_count=item.get("cited_by_count") or 0,
                oa_status=open_access.get("oa_status") or "",
                concepts=concepts,
            )
            if open_access.get("oa_url"):
                paper["full_text_url"] = open_access["oa_url"]
                paper["full_text_status"] = "available"
            papers.append(paper)
        return papers
