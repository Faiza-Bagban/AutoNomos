import pytest

from app.agents import code_generator
from app.agents.errors import AgentExecutionError
from app.core.llm import LLMError
from app.schemas.state import AgentName, AgentStatus, initial_state


async def test_extracts_code_from_fenced_block(monkeypatch):
    async def _fake_call_claude(**_kwargs):
        return "Here you go:\n```python\nprint('hi')\n```\n"

    monkeypatch.setattr(code_generator, "call_claude", _fake_call_claude)

    state = initial_state("run-1", "topic")
    result = await code_generator.code_generator_node(state)

    assert result["generated_code"] == "print('hi')"
    assert result["agent_statuses"][AgentName.CODE_GENERATOR.value] == AgentStatus.COMPLETE.value


async def test_falls_back_to_raw_text_when_unfenced(monkeypatch):
    async def _fake_call_claude(**_kwargs):
        return "print('hi')"

    monkeypatch.setattr(code_generator, "call_claude", _fake_call_claude)

    state = initial_state("run-1", "topic")
    result = await code_generator.code_generator_node(state)

    assert result["generated_code"] == "print('hi')"


async def test_includes_latest_critic_feedback_in_prompt_when_looping(monkeypatch):
    captured_prompts = []

    async def _fake_call_claude(**kwargs):
        captured_prompts.append(kwargs["prompt"])
        return "```python\nprint('revised')\n```"

    monkeypatch.setattr(code_generator, "call_claude", _fake_call_claude)

    state = initial_state("run-1", "topic")
    state["generated_code"] = "print('old')"
    state["critic_feedback"] = [{"iteration": 1, "approved": False, "comments": "add error handling"}]

    await code_generator.code_generator_node(state)

    assert "add error handling" in captured_prompts[0]
    assert "print('old')" in captured_prompts[0]


async def test_raises_agent_execution_error_on_llm_failure(monkeypatch):
    async def _fake_call_claude(**_kwargs):
        raise LLMError("boom")

    monkeypatch.setattr(code_generator, "call_claude", _fake_call_claude)

    state = initial_state("run-1", "topic")
    with pytest.raises(AgentExecutionError):
        await code_generator.code_generator_node(state)
