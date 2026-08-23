"""Code Generator agent: writes runnable experiment code from the design doc.

On a critic-loop iteration (critic_feedback non-empty), the most recent
feedback is included so the revision actually addresses what was flagged
last time, instead of regenerating from scratch.
"""

import logging
import re

from app.agents.errors import AgentExecutionError
from app.core.config import get_settings
from app.core.llm import LLMError, call_llm
from app.schemas.state import AgentName, AgentStatus, ResearchState

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = (
    "You are the Code Generator in a multi-agent research copilot. Given an experiment "
    "design (and, if provided, a critic's feedback on your previous attempt), write a "
    "single self-contained Python script that implements the experiment. Prefer widely "
    "available libraries. Respond with exactly one fenced ```python code block and nothing "
    "else."
)

_CODE_BLOCK_RE = re.compile(r"```(?:python)?\s*\n(.*?)```", re.DOTALL)


def _extract_code(text: str) -> str:
    match = _CODE_BLOCK_RE.search(text)
    return match.group(1).strip() if match else text.strip()


def _build_prompt(topic: str, experiment_design: str, generated_code: str, latest_feedback: str) -> str:
    parts = [
        f"Research topic: {topic}",
        f"Experiment design:\n{experiment_design}",
    ]
    if latest_feedback:
        parts.append(
            f"Your previous code draft:\n```python\n{generated_code}\n```\n\n"
            f"Critic feedback to address:\n{latest_feedback}"
        )
    parts.append("Write the Python script now.")
    return "\n\n".join(parts)


async def code_generator_node(state: ResearchState) -> dict:
    settings = get_settings()
    feedback_history = state["critic_feedback"]
    latest_feedback = feedback_history[-1]["comments"] if feedback_history else ""

    try:
        raw = await call_llm(
            base_url=settings.ollama_base_url,
            model=settings.model_for(AgentName.CODE_GENERATOR.value),
            system=_SYSTEM_PROMPT,
            prompt=_build_prompt(
                state["topic"], state["experiment_design"], state["generated_code"], latest_feedback
            ),
        )
    except LLMError as exc:
        logger.warning("Code Generator failed for run %s: %s", state["run_id"], exc)
        raise AgentExecutionError(AgentName.CODE_GENERATOR.value, str(exc)) from exc

    return {
        "current_agent": AgentName.CODE_GENERATOR.value,
        "agent_statuses": {
            **state["agent_statuses"],
            AgentName.CODE_GENERATOR.value: AgentStatus.COMPLETE.value,
        },
        "generated_code": _extract_code(raw),
    }
