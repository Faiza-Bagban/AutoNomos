"""LangGraph state schema shared by all agent nodes in the research pipeline."""

import operator
from enum import StrEnum
from typing import Annotated, NotRequired, TypedDict


class AgentName(StrEnum):
    LIT_SCOUT = "lit_scout"
    LITERATURE_REVIEWER = "literature_reviewer"
    EXPERIMENT_DESIGNER = "experiment_designer"
    CODE_GENERATOR = "code_generator"
    CRITIC = "critic"
    WRITER = "writer"


class AgentStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETE = "complete"
    ERROR = "error"


class Paper(TypedDict):
    title: str
    authors: list[str]
    abstract: str
    url: str
    source: str  # "arxiv" | "semantic_scholar" | "crossref" | "openalex" | "ieee_xplore"
    published: str  # ISO date string, may be empty if unknown

    # All fields below are NotRequired: not every source provides them, so callers
    # should use paper.get("field", default) rather than paper["field"].
    venue: NotRequired[str]  # journal/conference name, e.g. "IEEE Transactions on ..."
    doi: NotRequired[str]  # bare DOI (no "https://doi.org/" prefix), used for cross-source
    # dedup, Unpaywall lookups, and BibTeX key generation
    citation_count: NotRequired[int]
    oa_status: NotRequired[str]  # "gold" | "green" | "hybrid" | "bronze" | "diamond" | "closed"
    concepts: NotRequired[list[str]]  # OpenAlex topic/concept tags, e.g. ["Anomaly detection"]
    high_impact: NotRequired[bool]  # top quartile by citation_count *within this run's own
    # results* - a locally-computed proxy, NOT a Scimago SJR journal quartile. Scimago's CSV
    # export is behind a Cloudflare JS challenge with no legitimate automated access, so this
    # substitutes a citation-based signal instead of silently dropping the feature or scraping
    # around the site's protection. See backend/README.md for the full rationale.
    full_text_url: NotRequired[str]  # direct link to a legally-available full-text PDF, if any
    full_text_status: NotRequired[str]  # "available" | "unavailable" | "source_limited:no_full_text_access"


class CriticFeedback(TypedDict):
    iteration: int
    approved: bool
    comments: str


class PaperNote(TypedDict):
    """Structured per-paper note produced by the Literature Reviewer, grounded in
    the paper's abstract (and a full-text excerpt when Unpaywall found one and it
    was actually downloadable - many publisher-hosted PDFs aren't, e.g. ACM's own
    site returns a Cloudflare challenge instead of the PDF).
    """

    paper_index: int  # matches the [n] numbering from format_papers, for citation consistency
    contribution: str
    method: str
    dataset_domain: str
    key_result: str
    limitation: str


def _keep_last(_current: str, new: str) -> str:
    """Reducer for scalar fields that should simply be overwritten by the latest node."""
    return new


class ResearchState(TypedDict):
    """Full pipeline state, persisted via the LangGraph sqlite checkpointer.

    List fields use `operator.add` so each node can return only the slice it
    produced (e.g. a Critic node returns `critic_feedback: [new_entry]`) and
    LangGraph appends it to the running history instead of overwriting it.
    """

    run_id: str
    topic: str
    high_impact_only: bool  # if True, Lit Scout drops papers not tagged high_impact
    target_journal: str  # free text; used only at LaTeX export time to pick a template

    papers: Annotated[list[Paper], operator.add]
    paper_notes: Annotated[list[PaperNote], operator.add]
    literature_review: Annotated[str, _keep_last]  # thematically-grouped synthesis, [n] citations
    research_gaps: Annotated[str, _keep_last]  # cross-paper gap analysis, distinct from literature_review
    experiment_design: Annotated[str, _keep_last]
    generated_code: Annotated[str, _keep_last]
    critic_feedback: Annotated[list[CriticFeedback], operator.add]
    critic_iteration: int
    max_critic_iterations: int
    final_report: Annotated[str, _keep_last]

    current_agent: Annotated[str, _keep_last]
    agent_statuses: dict[str, str]
    errors: Annotated[list[str], operator.add]


def initial_state(
    run_id: str,
    topic: str,
    max_critic_iterations: int = 3,
    high_impact_only: bool = False,
    target_journal: str = "",
) -> ResearchState:
    return ResearchState(
        run_id=run_id,
        topic=topic,
        high_impact_only=high_impact_only,
        target_journal=target_journal,
        papers=[],
        paper_notes=[],
        literature_review="",
        research_gaps="",
        experiment_design="",
        generated_code="",
        critic_feedback=[],
        critic_iteration=0,
        max_critic_iterations=max_critic_iterations,
        final_report="",
        current_agent="",
        agent_statuses={name.value: AgentStatus.PENDING.value for name in AgentName},
        errors=[],
    )
