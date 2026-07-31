"""Literature Reviewer agent: turns Lit Scout's papers into structured per-paper
notes, a thematically-grouped synthesis, and a distinct cross-paper gap analysis.

Only reviews the top `papers_prompt_limit` papers - the same limit Experiment
Designer and Writer use for their own numbered literature list, so a citation
number like [3] means the same paper in every agent's output. Local LLM inference
is also slow enough that reviewing dozens of papers in one call isn't practical;
focusing on the most relevant subset produces a sharper review anyway.

For papers with a full_text_url, attempts to download and extract the actual PDF
text (bounded concurrency, same pattern as Unpaywall enrichment in lit_scout.py)
to ground notes in more than just the abstract - best-effort, since many
publisher-hosted PDFs are behind anti-bot protection (verified live: dl.acm.org
returns a Cloudflare challenge instead of the PDF for a URL Unpaywall itself
classified as open access). Falls back to abstract-only per paper when full text
isn't available or fails to download/parse.
"""

import asyncio
import json
import logging
import re

from app.agents.errors import AgentExecutionError
from app.agents.prompts import format_papers
from app.agents.tools.fulltext_tool import fetch_full_text
from app.core.config import Settings, get_settings
from app.core.llm import LLMError, call_llm
from app.schemas.state import AgentName, AgentStatus, Paper, PaperNote, ResearchState

logger = logging.getLogger(__name__)

_MAX_CONCURRENT_FULLTEXT_FETCHES = 5

_SYSTEM_PROMPT = (
    "You are the Literature Reviewer in a multi-agent research copilot. You are given a "
    "numbered list of papers (title, authors, venue, abstract, and sometimes a full-text "
    "excerpt) relevant to a research topic. Respond with a single JSON object with exactly "
    "three keys:\n"
    '"paper_notes": an array with one object per paper, each with "paper_index" (matching '
    'the given numbering), "contribution", "method", "dataset_domain", "key_result", and '
    '"limitation" - all grounded in that specific paper\'s content, one or two sentences each.\n'
    '"literature_review": a markdown synthesis that GROUPS the papers by theme or approach '
    "(not one bullet per paper) and cites them inline with their bracketed number, e.g. "
    "'Several approaches use contrastive objectives [2][4].'\n"
    '"research_gaps": markdown analysis of what is genuinely under-addressed across the '
    "whole set - recurring limitations shared by multiple papers, method/domain combinations "
    "nobody has tried, small or synthetic-only datasets, contradictory results between "
    "papers, and recency gaps. This must be cross-paper analysis that references specific "
    "papers by number, not a restatement of each paper's own stated limitation."
)

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*\n?(.*?)```", re.DOTALL)


def _build_prompt(topic: str, papers_summary: str) -> str:
    return f"Research topic: {topic}\n\nPapers:\n{papers_summary}\n\nProduce the JSON object now."


def _parse_response(text: str) -> dict | None:
    match = _JSON_BLOCK_RE.search(text)
    candidate = match.group(1).strip() if match else text.strip()
    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


def _coerce_paper_notes(raw_notes: object) -> list[PaperNote]:
    if not isinstance(raw_notes, list):
        return []
    notes: list[PaperNote] = []
    for item in raw_notes:
        if not isinstance(item, dict):
            continue
        try:
            notes.append(
                PaperNote(
                    paper_index=int(item.get("paper_index", 0)),
                    contribution=str(item.get("contribution", "")),
                    method=str(item.get("method", "")),
                    dataset_domain=str(item.get("dataset_domain", "")),
                    key_result=str(item.get("key_result", "")),
                    limitation=str(item.get("limitation", "")),
                )
            )
        except (TypeError, ValueError):
            continue
    return notes


async def _fetch_full_texts(papers: list[Paper], settings: Settings) -> dict[int, str]:
    """Returns {paper_index: extracted_text} for papers where extraction succeeded
    (1-indexed, matching format_papers' numbering). Papers with no full_text_url, or
    where the fetch/parse failed, are simply absent from the result - never raises.
    """
    semaphore = asyncio.Semaphore(_MAX_CONCURRENT_FULLTEXT_FETCHES)

    async def _bounded(index: int, url: str) -> tuple[int, str]:
        async with semaphore:
            text = await fetch_full_text(url, settings.fulltext_max_chars, settings.fulltext_fetch_timeout)
            return index, text

    tasks = [
        _bounded(index, paper["full_text_url"])
        for index, paper in enumerate(papers, start=1)
        if paper.get("full_text_url")
    ]
    if not tasks:
        return {}

    results = await asyncio.gather(*tasks)
    return {index: text for index, text in results if text}


async def literature_reviewer_node(state: ResearchState) -> dict:
    settings = get_settings()
    papers = state["papers"][: settings.papers_prompt_limit]

    if not papers:
        return {
            "current_agent": AgentName.LITERATURE_REVIEWER.value,
            "agent_statuses": {
                **state["agent_statuses"],
                AgentName.LITERATURE_REVIEWER.value: AgentStatus.COMPLETE.value,
            },
            "paper_notes": [],
            "literature_review": "",
            "research_gaps": "",
        }

    full_texts = await _fetch_full_texts(papers, settings)
    papers_summary = format_papers(papers, limit=len(papers))
    if full_texts:
        excerpts = "\n\n".join(
            f"[{index}] full-text excerpt:\n{text}" for index, text in sorted(full_texts.items())
        )
        papers_summary = f"{papers_summary}\n\n{excerpts}"

    try:
        raw = await call_llm(
            base_url=settings.ollama_base_url,
            model=settings.model_for(AgentName.LITERATURE_REVIEWER.value),
            system=_SYSTEM_PROMPT,
            prompt=_build_prompt(state["topic"], papers_summary),
            max_tokens=8192,
            json_mode=True,
        )
    except LLMError as exc:
        logger.warning("Literature Reviewer failed for run %s: %s", state["run_id"], exc)
        raise AgentExecutionError(AgentName.LITERATURE_REVIEWER.value, str(exc)) from exc

    payload = _parse_response(raw)
    errors: list[str] = []
    if payload is None:
        # Degrade gracefully rather than crash the run: use the raw response as the
        # literature review text (still useful to a reader) with empty structured
        # notes/gaps, same "unparseable -> best-effort fallback" philosophy as Critic.
        logger.warning(
            "Literature Reviewer returned an unparseable response for run %s; using raw text",
            state["run_id"],
        )
        errors.append("literature_reviewer: unparseable response, using raw text as literature_review")
        paper_notes: list[PaperNote] = []
        literature_review = raw.strip()
        research_gaps = ""
    else:
        paper_notes = _coerce_paper_notes(payload.get("paper_notes"))
        literature_review = str(payload.get("literature_review") or "").strip()
        research_gaps = str(payload.get("research_gaps") or "").strip()

    return {
        "current_agent": AgentName.LITERATURE_REVIEWER.value,
        "agent_statuses": {
            **state["agent_statuses"],
            AgentName.LITERATURE_REVIEWER.value: AgentStatus.COMPLETE.value,
        },
        "paper_notes": paper_notes,
        "literature_review": literature_review,
        "research_gaps": research_gaps,
        "errors": errors,
    }
