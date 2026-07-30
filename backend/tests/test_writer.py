import pytest

from app.agents import writer
from app.agents.errors import AgentExecutionError
from app.core.llm import LLMError
from app.schemas.state import AgentName, AgentStatus, initial_state


async def test_writer_sets_final_report_on_success(monkeypatch):
    async def _fake_call_claude(**_kwargs):
        return "# Final Report\n..."

    monkeypatch.setattr(writer, "call_claude", _fake_call_claude)

    state = initial_state("run-1", "topic")
    result = await writer.writer_node(state)

    assert result["final_report"] == "# Final Report\n..."
    assert result["agent_statuses"][AgentName.WRITER.value] == AgentStatus.COMPLETE.value


async def test_writer_raises_agent_execution_error_on_llm_failure(monkeypatch):
    async def _fake_call_claude(**_kwargs):
        raise LLMError("boom")

    monkeypatch.setattr(writer, "call_claude", _fake_call_claude)

    state = initial_state("run-1", "topic")
    with pytest.raises(AgentExecutionError):
        await writer.writer_node(state)
