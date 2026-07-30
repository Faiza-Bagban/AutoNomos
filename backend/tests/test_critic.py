import pytest

from app.agents import critic
from app.agents.errors import AgentExecutionError
from app.core.llm import LLMError
from app.schemas.state import AgentName, AgentStatus, initial_state


async def test_parses_approved_verdict(monkeypatch):
    async def _fake_call_claude(**_kwargs):
        return '```json\n{"approved": true, "comments": "looks good"}\n```'

    monkeypatch.setattr(critic, "call_claude", _fake_call_claude)

    state = initial_state("run-1", "topic")
    result = await critic.critic_node(state)

    assert result["critic_feedback"][0]["approved"] is True
    assert result["critic_feedback"][0]["comments"] == "looks good"
    assert result["critic_iteration"] == 1
    assert result["errors"] == []
    assert result["agent_statuses"][AgentName.CRITIC.value] == AgentStatus.COMPLETE.value


async def test_parses_unfenced_json(monkeypatch):
    async def _fake_call_claude(**_kwargs):
        return '{"approved": false, "comments": "needs work"}'

    monkeypatch.setattr(critic, "call_claude", _fake_call_claude)

    state = initial_state("run-1", "topic")
    result = await critic.critic_node(state)

    assert result["critic_feedback"][0]["approved"] is False
    assert result["critic_feedback"][0]["comments"] == "needs work"


async def test_degrades_gracefully_on_unparseable_verdict(monkeypatch):
    async def _fake_call_claude(**_kwargs):
        return "I think this code looks fine overall, roughly speaking."

    monkeypatch.setattr(critic, "call_claude", _fake_call_claude)

    state = initial_state("run-1", "topic")
    result = await critic.critic_node(state)

    assert result["critic_feedback"][0]["approved"] is False
    assert len(result["errors"]) == 1
    assert "unparseable" in result["errors"][0]


async def test_raises_agent_execution_error_on_llm_failure(monkeypatch):
    async def _fake_call_claude(**_kwargs):
        raise LLMError("boom")

    monkeypatch.setattr(critic, "call_claude", _fake_call_claude)

    state = initial_state("run-1", "topic")
    with pytest.raises(AgentExecutionError):
        await critic.critic_node(state)
