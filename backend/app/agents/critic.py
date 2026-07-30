"""Critic agent: reviews the design + generated code and decides whether to loop back.

The routing logic in app/agents/graph.py reads `critic_feedback[-1]["approved"]` and
`critic_iteration` vs `max_critic_iterations` to decide whether to send the pipeline
back to the Code Generator or forward to the Writer - so this node's only real job is
to produce that verdict.
"""

import json
import logging
import re

from app.agents.errors import AgentExecutionError
from app.core.config import get_settings
from app.core.llm import LLMError, call_claude
from app.schemas.state import AgentName, AgentStatus, ResearchState

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = (
    "You are the Critic in a multi-agent research copilot, reviewing an experiment design "
    "and its generated code for soundness, correctness, and whether the code actually "
    "implements the design. Respond with exactly one fenced ```json code block containing "
    'an object of the form {"approved": true|false, "comments": "..."} and nothing else. '
    "Set approved to true only if the code is ready to run as-is."
)

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*\n?(.*?)```", re.DOTALL)


def _parse_verdict(text: str) -> tuple[bool, str] | None:
    match = _JSON_BLOCK_RE.search(text)
    candidate = match.group(1).strip() if match else text.strip()
    try:
        payload = json.loads(candidate)
        return bool(payload["approved"]), str(payload.get("comments", ""))
    except (json.JSONDecodeError, KeyError, TypeError):
        return None


def _build_prompt(experiment_design: str, generated_code: str) -> str:
    return (
        f"Experiment design:\n{experiment_design}\n\n"
        f"Generated code:\n```python\n{generated_code}\n```\n\n"
        "Review it now."
    )


async def critic_node(state: ResearchState) -> dict:
    settings = get_settings()
    iteration = state["critic_iteration"] + 1
    errors: list[str] = []

    try:
        raw = await call_claude(
            api_key=settings.anthropic_api_key,
            model=settings.anthropic_model,
            system=_SYSTEM_PROMPT,
            prompt=_build_prompt(state["experiment_design"], state["generated_code"]),
        )
    except LLMError as exc:
        logger.warning("Critic failed for run %s: %s", state["run_id"], exc)
        raise AgentExecutionError(AgentName.CRITIC.value, str(exc)) from exc

    verdict = _parse_verdict(raw)
    if verdict is None:
        # Malformed/unparseable response: degrade gracefully rather than crash the run.
        # Treated as "not approved" - bounded by max_critic_iterations either way, so
        # this can never loop forever.
        logger.warning("Critic returned an unparseable verdict for run %s; treating as not approved", state["run_id"])
        errors.append(f"critic: unparseable verdict on iteration {iteration}, treating as not approved")
        approved, comments = False, raw[:500]
    else:
        approved, comments = verdict

    return {
        "current_agent": AgentName.CRITIC.value,
        "agent_statuses": {
            **state["agent_statuses"],
            AgentName.CRITIC.value: AgentStatus.COMPLETE.value,
        },
        "critic_iteration": iteration,
        "critic_feedback": [
            {
                "iteration": iteration,
                "approved": approved,
                "comments": comments,
            }
        ],
        "errors": errors,
    }
