"""Experiment Designer agent: turns literature findings into a concrete experiment plan."""

import logging

from app.agents.errors import AgentExecutionError
from app.agents.prompts import format_papers
from app.core.config import get_settings
from app.core.llm import LLMError, call_claude
from app.schemas.state import AgentName, AgentStatus, ResearchState

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = (
    "You are the Experiment Designer in a multi-agent research copilot. Given a research "
    "topic and a summary of relevant literature, produce a concrete, actionable experiment "
    "design a researcher could implement. Be specific about datasets/benchmarks, baselines, "
    "the proposed method, evaluation metrics, and success criteria. Respond in markdown only - "
    "no preamble."
)


def _build_prompt(topic: str, papers_summary: str) -> str:
    return (
        f"Research topic: {topic}\n\n"
        f"Relevant literature found so far:\n{papers_summary}\n\n"
        "Write the experiment design as a markdown document with sections: "
        "## Objective, ## Related Work Summary, ## Proposed Method, ## Datasets & Baselines, "
        "## Evaluation Metrics, ## Success Criteria."
    )


async def experiment_designer_node(state: ResearchState) -> dict:
    settings = get_settings()
    papers_summary = format_papers(state["papers"])

    try:
        design = await call_claude(
            api_key=settings.anthropic_api_key,
            model=settings.anthropic_model,
            system=_SYSTEM_PROMPT,
            prompt=_build_prompt(state["topic"], papers_summary),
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
