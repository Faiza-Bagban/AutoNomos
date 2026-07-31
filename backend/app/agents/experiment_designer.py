"""Experiment Designer agent: turns literature findings into a concrete experiment plan."""

import logging

from app.agents.errors import AgentExecutionError
from app.agents.prompts import format_papers
from app.core.config import get_settings
from app.core.llm import LLMError, call_llm
from app.schemas.state import AgentName, AgentStatus, ResearchState

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = (
    "You are the Experiment Designer in a multi-agent research copilot. Given a research "
    "topic, a summary of relevant literature, and (if available) an analysis of gaps in "
    "that literature, produce a concrete, actionable experiment design a researcher could "
    "implement. Where reasonable, explicitly address at least one identified gap rather than "
    "just repeating what prior work already did. Be specific about datasets/benchmarks, "
    "baselines, the proposed method, evaluation metrics, and success criteria. Respond in "
    "markdown only - no preamble."
)


def _build_prompt(topic: str, papers_summary: str, research_gaps: str) -> str:
    gaps_section = (
        f"Identified gaps in the current literature:\n{research_gaps}\n\n"
        if research_gaps
        else ""
    )
    return (
        f"Research topic: {topic}\n\n"
        f"Relevant literature found so far:\n{papers_summary}\n\n"
        f"{gaps_section}"
        "Write the experiment design as a markdown document with sections: "
        "## Objective, ## Related Work Summary, ## Proposed Method, ## Datasets & Baselines, "
        "## Evaluation Metrics, ## Success Criteria."
    )


async def experiment_designer_node(state: ResearchState) -> dict:
    settings = get_settings()
    papers_summary = format_papers(state["papers"], limit=settings.papers_prompt_limit)

    try:
        design = await call_llm(
            base_url=settings.ollama_base_url,
            model=settings.model_for(AgentName.EXPERIMENT_DESIGNER.value),
            system=_SYSTEM_PROMPT,
            prompt=_build_prompt(state["topic"], papers_summary, state.get("research_gaps", "")),
        )
    except LLMError as exc:
        logger.warning("Experiment Designer failed for run %s: %s", state["run_id"], exc)
        raise AgentExecutionError(AgentName.EXPERIMENT_DESIGNER.value, str(exc)) from exc

    return {
        "current_agent": AgentName.EXPERIMENT_DESIGNER.value,
        "agent_statuses": {
            **state["agent_statuses"],
            AgentName.EXPERIMENT_DESIGNER.value: AgentStatus.COMPLETE.value,
        },
        "experiment_design": design,
    }
