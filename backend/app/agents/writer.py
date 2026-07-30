"""Writer agent: compiles the final markdown research report."""

import logging

from app.agents.errors import AgentExecutionError
from app.agents.prompts import format_critic_history, format_papers
from app.core.config import get_settings
from app.core.llm import LLMError, call_llm
from app.schemas.state import AgentName, AgentStatus, ResearchState

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = (
    "You are the Writer in a multi-agent research copilot. Compile the pipeline's output "
    "into a polished final research report in markdown, suitable for a reader who wasn't "
    "involved in producing it. Include the experiment design, a summary of the generated "
    "code and what it does, and the critic review history. "
    "You are given a numbered literature list like '[1] Title (Authors; Venue, Year) - URL'. "
    "Whenever you state a fact or method that comes from one of these papers, cite it inline "
    "using that same bracketed number, e.g. 'contrastive objectives improve robustness [2].' "
    "Do not invent your own numbering and do not cite a number that isn't in the list. "
    "End the report with a '## References' section listing every numbered paper exactly once, "
    "in the format '[n] Authors. Title. Venue, Year. URL.' "
    "Respond in markdown only - no preamble."
)


def _build_prompt(state: ResearchState) -> str:
    return (
        f"Research topic: {state['topic']}\n\n"
        f"Literature reviewed:\n{format_papers(state['papers'])}\n\n"
        f"Experiment design:\n{state['experiment_design']}\n\n"
        f"Generated code:\n```python\n{state['generated_code']}\n```\n\n"
        f"Critic review history:\n{format_critic_history(state['critic_feedback'])}\n\n"
        "Write the final report now, with sections: # <Title>, ## Summary, "
        "## Literature Review, ## Experiment Design, ## Implementation, ## Critic Review, "
        "## Conclusion, ## References."
    )


async def writer_node(state: ResearchState) -> dict:
    settings = get_settings()

    try:
        report = await call_llm(
            base_url=settings.ollama_base_url,
            model=settings.ollama_model,
            system=_SYSTEM_PROMPT,
            prompt=_build_prompt(state),
            max_tokens=8192,
        )
    except LLMError as exc:
        logger.warning("Writer failed for run %s: %s", state["run_id"], exc)
        raise AgentExecutionError(AgentName.WRITER.value, str(exc)) from exc

    return {
        "current_agent": AgentName.WRITER.value,
        "agent_statuses": {
            **state["agent_statuses"],
            AgentName.WRITER.value: AgentStatus.COMPLETE.value,
        },
        "final_report": report,
    }
