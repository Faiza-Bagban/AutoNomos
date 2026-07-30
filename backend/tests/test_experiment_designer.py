import pytest

from app.agents import experiment_designer
from app.agents.errors import AgentExecutionError
from app.core.llm import LLMError
from app.schemas.state import AgentName, AgentStatus, initial_state


async def test_experiment_designer_sets_design_on_success(monkeypatch):
    async def _fake_call_claude(**_kwargs):
        return "## Objective\nDo the thing."

    monkeypatch.setattr(experiment_designer, "call_claude", _fake_call_claude)

    state = initial_state("run-1", "graph neural networks")
    result = await experiment_designer.experiment_designer_node(state)

    assert result["experiment_design"] == "## Objective\nDo the thing."
    assert result["agent_statuses"][AgentName.EXPERIMENT_DESIGNER.value] == AgentStatus.COMPLETE.value


async def test_experiment_designer_raises_agent_execution_error_on_llm_failure(monkeypatch):
    async def _fake_call_claude(**_kwargs):
        raise LLMError("rate limited")

    monkeypatch.setattr(experiment_designer, "call_claude", _fake_call_claude)

    state = initial_state("run-1", "graph neural networks")
    with pytest.raises(AgentExecutionError) as exc_info:
        await experiment_designer.experiment_designer_node(state)

    assert exc_info.value.agent == AgentName.EXPERIMENT_DESIGNER.value
