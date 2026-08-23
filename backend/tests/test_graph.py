from pathlib import Path

import pytest

from app.agents import code_generator, critic, experiment_designer, lit_scout, literature_reviewer, writer
from app.agents.graph import _route_after_critic, compiled_graph
from app.core.config import Settings
from app.schemas.state import AgentName, AgentStatus, initial_state


def _state_with_feedback(approved: bool, iteration: int, max_iterations: int = 3):
    state = initial_state("run-x", "topic", max_critic_iterations=max_iterations)
    state["critic_iteration"] = iteration
    state["critic_feedback"] = [{"iteration": iteration, "approved": approved, "comments": ""}]
    return state


def test_route_loops_back_when_not_approved_and_iterations_remain():
    state = _state_with_feedback(approved=False, iteration=1, max_iterations=3)
    assert _route_after_critic(state) == AgentName.CODE_GENERATOR.value


def test_route_forwards_to_writer_when_approved():
    state = _state_with_feedback(approved=True, iteration=1, max_iterations=3)
    assert _route_after_critic(state) == AgentName.WRITER.value


def test_route_forwards_to_writer_when_iterations_exhausted():
    state = _state_with_feedback(approved=False, iteration=3, max_iterations=3)
    assert _route_after_critic(state) == AgentName.WRITER.value


def test_route_defaults_to_code_generator_with_no_feedback_yet():
    state = initial_state("run-x", "topic")
    assert _route_after_critic(state) == AgentName.CODE_GENERATOR.value


@pytest.mark.asyncio
async def test_full_pipeline_run_reaches_writer_and_completes_all_agents(monkeypatch, tmp_path):
    async def _fake_review(**_kwargs):
        return (
            '```json\n{"paper_notes": [], "literature_review": "fake review [1]", '
            '"research_gaps": "fake gaps"}\n```'
        )

    async def _fake_design(**_kwargs):
        return "## Objective\nfake design"

    async def _fake_code(**_kwargs):
        return "```python\nprint('fake code')\n```"

    async def _fake_verdict(**_kwargs):
        return '```json\n{"approved": true, "comments": "looks good"}\n```'

    async def _fake_report(**_kwargs):
        return "# Final Report\nfake report"

    monkeypatch.setattr(literature_reviewer, "call_llm", _fake_review)
    monkeypatch.setattr(experiment_designer, "call_llm", _fake_design)
    monkeypatch.setattr(code_generator, "call_llm", _fake_code)
    monkeypatch.setattr(critic, "call_llm", _fake_verdict)
    monkeypatch.setattr(writer, "call_llm", _fake_report)

    # Lit Scout hits the real arXiv/Semantic Scholar APIs in this test (by design -
    # it's the one true end-to-end integration test) and therefore really persists
    # to Chroma too; redirect that to tmp_path instead of backend/data/chroma. Uses
    # pytest's tmp_path (not tempfile.TemporaryDirectory()) because Chroma doesn't
    # release its sqlite/index file handles before a `with` block exits, which
    # raises a PermissionError on Windows during that context manager's cleanup.
    monkeypatch.setattr(
        lit_scout, "get_settings", lambda: Settings(chroma_persist_dir=str(tmp_path / "chroma"))
    )

    db_path = str(tmp_path / "checkpoints.sqlite")
    state = initial_state("run-e2e", "graph neural networks", max_critic_iterations=1)

    async with compiled_graph(db_path) as graph:
        final_state = await graph.ainvoke(state, config={"configurable": {"thread_id": "run-e2e"}})

    assert final_state["current_agent"] == AgentName.WRITER.value
    for agent in AgentName:
        assert final_state["agent_statuses"][agent.value] == AgentStatus.COMPLETE.value
    assert final_state["critic_iteration"] == 1
