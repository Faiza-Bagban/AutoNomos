"""LangGraph state schema shared by all agent nodes in the research pipeline."""

import operator
from enum import StrEnum
from typing import Annotated, NotRequired, TypedDict


class AgentName(StrEnum):
    LIT_SCOUT = "lit_scout"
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
    source: str  # "arxiv" | "semantic_scholar" | "crossref"
    published: str  # ISO date string, may be empty if unknown
    venue: NotRequired[str]  # journal/conference name, e.g. "IEEE Transactions on ..." - not
    # every source provides one, so callers should use paper.get("venue", "") rather than
    # paper["venue"]


class CriticFeedback(TypedDict):
    iteration: int
    approved: bool
    comments: str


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

    papers: Annotated[list[Paper], operator.add]
    experiment_design: Annotated[str, _keep_last]
    generated_code: Annotated[str, _keep_last]
    critic_feedback: Annotated[list[CriticFeedback], operator.add]
    critic_iteration: int
    max_critic_iterations: int
    final_report: Annotated[str, _keep_last]

    current_agent: Annotated[str, _keep_last]
    agent_statuses: dict[str, str]
    errors: Annotated[list[str], operator.add]


def initial_state(run_id: str, topic: str, max_critic_iterations: int = 3) -> ResearchState:
    return ResearchState(
        run_id=run_id,
        topic=topic,
        papers=[],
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
