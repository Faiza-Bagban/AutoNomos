"""Lit Scout agent: searches arXiv + Semantic Scholar + CrossRef for papers relevant
to the topic.

CrossRef indexes DOI metadata across nearly all publishers - including IEEE and ACM
journals/conferences - broadening coverage beyond arXiv preprints without needing
IEEE Xplore's registered API key or scraping ACM's paywalled site (neither of which
has a legitimate free, unauthenticated option).

All three sources are queried concurrently. Any source failing (network error, rate
limit, malformed response) is caught and recorded in `state["errors"]` rather than
raising — the pipeline degrades gracefully and proceeds with whatever results did
come back, only marking the node as ERROR if every source failed to return anything.
"""

import asyncio
import logging

from app.agents.tools.arxiv_tool import search_arxiv
from app.agents.tools.crossref_tool import search_crossref
from app.agents.tools.exceptions import LiteratureSearchError
from app.agents.tools.semantic_scholar_tool import search_semantic_scholar
from app.core.config import get_settings
from app.core.vector_store import store_papers
from app.schemas.state import AgentName, AgentStatus, Paper, ResearchState

logger = logging.getLogger(__name__)


def _normalize_title(title: str) -> str:
    return " ".join(title.lower().split())


def _merge(existing: Paper, candidate: Paper) -> Paper:
    """Prefers whichever record has richer data for fields sources disagree on."""
    merged = dict(existing)
    if not merged.get("abstract") and candidate.get("abstract"):
        merged["abstract"] = candidate["abstract"]
    if not merged.get("venue") and candidate.get("venue"):
        merged["venue"] = candidate["venue"]
    return Paper(**merged)  # type: ignore[typeddict-item]


def _dedupe_papers(papers: list[Paper]) -> list[Paper]:
    deduped: dict[str, Paper] = {}
    for paper in papers:
        key = _normalize_title(paper["title"])
        if not key:
            continue
        existing = deduped.get(key)
        deduped[key] = _merge(existing, paper) if existing is not None else paper
    return list(deduped.values())


async def lit_scout_node(state: ResearchState) -> dict:
    settings = get_settings()
    topic = state["topic"]

    arxiv_result, s2_result, crossref_result = await asyncio.gather(
        search_arxiv(topic, max_results=settings.arxiv_max_results),
        search_semantic_scholar(
            topic,
            max_results=settings.arxiv_max_results,
            base_url=settings.semantic_scholar_base_url,
            api_key=settings.semantic_scholar_api_key,
        ),
        search_crossref(
            topic,
            max_results=settings.crossref_max_results,
            base_url=settings.crossref_base_url,
        ),
        return_exceptions=True,
    )

    raw_papers: list[Paper] = []
    errors: list[str] = []

    sources = (
        ("arxiv", arxiv_result),
        ("semantic_scholar", s2_result),
        ("crossref", crossref_result),
    )
    for source, result in sources:
        if isinstance(result, LiteratureSearchError):
            logger.warning("%s search failed for topic %r: %s", source, topic, result)
            errors.append(f"lit_scout/{source}: {result}")
            continue
        if isinstance(result, BaseException):
            raise result
        raw_papers.extend(result)

    papers = _dedupe_papers(raw_papers)
    status = AgentStatus.ERROR.value if not papers and errors else AgentStatus.COMPLETE.value

    try:
        await asyncio.to_thread(store_papers, settings.chroma_persist_dir, papers)
    except Exception as exc:  # noqa: BLE001 - persistence is best-effort, never fatal
        logger.warning("Failed to persist papers to the vector store: %s", exc)
        errors.append(f"lit_scout/vector_store: {exc}")

    return {
        "current_agent": AgentName.LIT_SCOUT.value,
        "agent_statuses": {**state["agent_statuses"], AgentName.LIT_SCOUT.value: status},
        "papers": papers,
        "errors": errors,
    }
