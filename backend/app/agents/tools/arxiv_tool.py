"""arXiv search tool — free, unauthenticated, no API key required."""

import asyncio
import logging

import arxiv

from app.agents.tools.exceptions import ArxivSearchError
from app.schemas.state import Paper

logger = logging.getLogger(__name__)


def _run_search(query: str, max_results: int) -> list[Paper]:
    client = arxiv.Client(page_size=min(max_results, 100), delay_seconds=3.0, num_retries=3)
    search = arxiv.Search(
        query=query,
        max_results=max_results,
        sort_by=arxiv.SortCriterion.Relevance,
    )

    papers: list[Paper] = []
    for result in client.results(search):
        papers.append(
            Paper(
                title=result.title.strip(),
                authors=[author.name for author in result.authors],
                abstract=(result.summary or "").strip(),
                url=result.entry_id,
                source="arxiv",
                published=result.published.isoformat() if result.published else "",
                venue="arXiv preprint",
            )
        )
    return papers


async def search_arxiv(query: str, max_results: int = 10) -> list[Paper]:
    """Runs the (blocking) arxiv client search in a worker thread."""

    try:
        return await asyncio.to_thread(_run_search, query, max_results)
    except arxiv.ArxivError as exc:
        raise ArxivSearchError(str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 - network/parse failures from the arxiv client
        raise ArxivSearchError(f"unexpected arXiv client failure: {exc}") from exc
