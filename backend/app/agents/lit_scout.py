"""Lit Scout agent: searches arXiv, Semantic Scholar, CrossRef, and OpenAlex (plus
optionally IEEE Xplore) for papers relevant to the topic, then enriches results with
full-text availability (Unpaywall) and a locally-computed citation-impact signal.

CrossRef and OpenAlex both index DOI metadata across nearly all publishers -
including IEEE and ACM journals/conferences - broadening coverage beyond arXiv
preprints without needing IEEE Xplore's registered API key or scraping ACM's
paywalled site (neither of which has a legitimate free, unauthenticated option).
IEEE Xplore's own metadata API is also supported, but only activates if
IEEE_XPLORE_API_KEY is configured (optional, free registration required elsewhere).

All search sources are queried concurrently. Any source failing (network error, rate
limit, malformed response) is caught and recorded in `state["errors"]` rather than
raising - the pipeline degrades gracefully and proceeds with whatever results did
come back, only marking the node ERROR if every source failed to return anything.

After merging/deduping (by DOI where available, else by normalized title), papers are
optionally enriched with Unpaywall full-text lookups (only if UNPAYWALL_EMAIL is
configured - a no-op otherwise), tagged with a locally-computed `high_impact` signal,
and ACM-published papers with no accessible full text are explicitly tagged
`source_limited:no_full_text_access` rather than silently looking unavailable for no
stated reason.
"""

import asyncio
import logging

from app.agents.tools.arxiv_tool import search_arxiv
from app.agents.tools.crossref_tool import search_crossref
from app.agents.tools.exceptions import LiteratureSearchError
from app.agents.tools.ieee_xplore_tool import search_ieee_xplore
from app.agents.tools.openalex_tool import search_openalex
from app.agents.tools.semantic_scholar_tool import search_semantic_scholar
from app.agents.tools.unpaywall_tool import enrich_with_unpaywall
from app.core.config import get_settings
from app.core.vector_store import store_papers
from app.schemas.state import AgentName, AgentStatus, Paper, ResearchState

logger = logging.getLogger(__name__)

_ACM_DOI_PREFIX = "10.1145/"
_MIN_PAPERS_FOR_IMPACT_RANKING = 4
_HIGH_IMPACT_PERCENTILE = 0.75


def _normalize_title(title: str) -> str:
    return " ".join(title.lower().split())


def _normalize_doi(doi: str) -> str:
    return doi.strip().lower().removeprefix("https://doi.org/")


def _merge(existing: Paper, candidate: Paper) -> Paper:
    """Prefers whichever record has richer data for fields sources disagree on."""
    merged = dict(existing)
    for field in ("abstract", "venue", "doi", "oa_status", "full_text_url", "full_text_status"):
        if not merged.get(field) and candidate.get(field):
            merged[field] = candidate[field]
    if not merged.get("concepts") and candidate.get("concepts"):
        merged["concepts"] = candidate["concepts"]
    if candidate.get("citation_count", 0) > merged.get("citation_count", 0):
        merged["citation_count"] = candidate["citation_count"]
    return Paper(**merged)  # type: ignore[typeddict-item]


def _dedupe_papers(papers: list[Paper]) -> list[Paper]:
    """Dedupes primarily by DOI (the authoritative identifier), falling back to
    normalized title for papers without one. If a DOI has already been seen under a
    different title-derived key (sources format titles slightly differently),
    subsequent entries with that DOI still collapse into the original entry.
    """
    by_key: dict[str, Paper] = {}
    doi_to_key: dict[str, str] = {}

    for paper in papers:
        title_key = _normalize_title(paper["title"])
        if not title_key:
            continue
        doi = _normalize_doi(paper.get("doi", ""))

        key = doi_to_key.get(doi) if doi else None
        if key is None:
            key = title_key
        if doi:
            doi_to_key[doi] = key

        existing = by_key.get(key)
        by_key[key] = _merge(existing, paper) if existing is not None else paper

    return list(by_key.values())


def _tag_high_impact(papers: list[Paper]) -> None:
    """Mutates papers in place. Tags the top quartile by citation_count *within this
    run's own results* - a locally-computed proxy, NOT a Scimago SJR journal quartile
    (see Paper.high_impact's docstring for why). Papers with no citation-count data
    from any source are left untagged (neither True nor False) rather than assumed
    low-impact - there just isn't enough data to say either way for those.
    """
    counts = sorted(p["citation_count"] for p in papers if "citation_count" in p)
    if len(counts) < _MIN_PAPERS_FOR_IMPACT_RANKING:
        return
    threshold = counts[int(len(counts) * _HIGH_IMPACT_PERCENTILE)]
    for paper in papers:
        if "citation_count" in paper:
            paper["high_impact"] = paper["citation_count"] >= threshold


def _tag_acm_full_text_limitation(papers: list[Paper]) -> None:
    """ACM has no public API and this project doesn't scrape their site, so an
    ACM-published paper Unpaywall couldn't find an OA copy for isn't just
    "unavailable" - it's specifically inaccessible through any source this project
    uses. Only overrides papers Unpaywall didn't already find a real copy for.
    """
    for paper in papers:
        doi = _normalize_doi(paper.get("doi", ""))
        if doi.startswith(_ACM_DOI_PREFIX) and paper.get("full_text_status") != "available":
            paper["full_text_status"] = "source_limited:no_full_text_access"


async def lit_scout_node(state: ResearchState) -> dict:
    settings = get_settings()
    topic = state["topic"]

    searches: list[tuple[str, "asyncio.Future[list[Paper]]"]] = [
        ("arxiv", search_arxiv(topic, max_results=settings.arxiv_max_results)),
        (
            "semantic_scholar",
            search_semantic_scholar(
                topic,
                max_results=settings.arxiv_max_results,
                base_url=settings.semantic_scholar_base_url,
                api_key=settings.semantic_scholar_api_key,
            ),
        ),
        (
            "crossref",
            search_crossref(
                topic, max_results=settings.crossref_max_results, base_url=settings.crossref_base_url
            ),
        ),
        (
            "openalex",
            search_openalex(
                topic,
                max_results=settings.openalex_max_results,
                base_url=settings.openalex_base_url,
                mailto=settings.openalex_mailto,
            ),
        ),
    ]
    if settings.ieee_xplore_api_key:
        searches.append(
            (
                "ieee_xplore",
                search_ieee_xplore(
                    topic,
                    max_results=settings.ieee_xplore_max_results,
                    base_url=settings.ieee_xplore_base_url,
                    api_key=settings.ieee_xplore_api_key,
                ),
            )
        )

    results = await asyncio.gather(*(coro for _source, coro in searches), return_exceptions=True)

    raw_papers: list[Paper] = []
    errors: list[str] = []

    for (source, _coro), result in zip(searches, results):
        if isinstance(result, LiteratureSearchError):
            logger.warning("%s search failed for topic %r: %s", source, topic, result)
            errors.append(f"lit_scout/{source}: {result}")
            continue
        if isinstance(result, BaseException):
            raise result
        raw_papers.extend(result)

    papers = _dedupe_papers(raw_papers)

    try:
        papers = await enrich_with_unpaywall(papers, settings.unpaywall_base_url, settings.unpaywall_email)
    except Exception as exc:  # noqa: BLE001 - enrichment is best-effort, never fatal
        logger.warning("Unpaywall enrichment failed: %s", exc)
        errors.append(f"lit_scout/unpaywall: {exc}")

    _tag_acm_full_text_limitation(papers)
    _tag_high_impact(papers)

    if state.get("high_impact_only"):
        pre_filter_count = len(papers)
        papers = [paper for paper in papers if paper.get("high_impact") is True]
        if pre_filter_count and not papers:
            errors.append(
                f"lit_scout/high_impact_only: filtered out all {pre_filter_count} paper(s) "
                "found - none were tagged high_impact"
            )

    status = AgentStatus.ERROR.value if not raw_papers and errors else AgentStatus.COMPLETE.value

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
