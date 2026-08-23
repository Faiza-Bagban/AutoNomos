import tempfile
from pathlib import Path

from app.agents import code_generator, critic, experiment_designer, lit_scout, literature_reviewer, writer
from app.agents.runner import execute_research_run
from app.core.config import Settings
from app.core.events import event_bus
from app.schemas.state import AgentName, AgentStatus


async def _drain(run_id: str) -> list:
    queue = event_bus.get_queue(run_id)
    events = []
    while True:
        item = await queue.get()
        if event_bus.is_done(item):
            break
        events.append(item)
    return events


async def test_runner_streams_content_payload_per_agent(monkeypatch, tmp_path):
    async def _fake_arxiv(*_a, **_kw):
        return [
            {
                "title": "A Paper",
                "authors": ["A. Author"],
                "abstract": "abstract",
                "url": "http://x",
                "source": "arxiv",
                "published": "2024",
            }
        ]

    async def _fake_s2(*_a, **_kw):
        return []

    async def _fake_crossref(*_a, **_kw):
        return []

    async def _fake_openalex(*_a, **_kw):
        return []

    async def _fake_review(**_kwargs):
        return '```json\n{"paper_notes": [], "literature_review": "review", "research_gaps": "gaps"}\n```'

    async def _fake_design(**_kwargs):
        return "## Objective\ndesign"

    async def _fake_code(**_kwargs):
        return "```python\nprint('hi')\n```"

    async def _fake_verdict(**_kwargs):
        return '```json\n{"approved": true, "comments": "ok"}\n```'

    async def _fake_report(**_kwargs):
        return "# Final Report"

    monkeypatch.setattr(lit_scout, "search_arxiv", _fake_arxiv)
    monkeypatch.setattr(lit_scout, "search_semantic_scholar", _fake_s2)
    monkeypatch.setattr(lit_scout, "search_crossref", _fake_crossref)
    monkeypatch.setattr(lit_scout, "search_openalex", _fake_openalex)
    # store_papers hits real disk (and downloads an embedding model on first use) -
    # mocked here to keep this test fast/isolated from backend/data/chroma.
    monkeypatch.setattr(lit_scout, "store_papers", lambda *_a, **_kw: None)
    monkeypatch.setattr(literature_reviewer, "call_llm", _fake_review)
    monkeypatch.setattr(experiment_designer, "call_llm", _fake_design)
    monkeypatch.setattr(code_generator, "call_llm", _fake_code)
    monkeypatch.setattr(critic, "call_llm", _fake_verdict)
    monkeypatch.setattr(writer, "call_llm", _fake_report)

    settings = Settings(checkpoint_db_path=str(Path(tmp_path) / "checkpoints.sqlite"))
    run_id = "run-runner-test"
    event_bus.register(run_id)

    await execute_research_run(run_id, "graph neural networks", 1, settings)
    events = await _drain(run_id)

    by_agent = {e.agent: e for e in events}

    assert by_agent[AgentName.LIT_SCOUT.value].data["papers"][0]["title"] == "A Paper"
    assert "literature_review" in by_agent[AgentName.LITERATURE_REVIEWER.value].data
    assert "experiment_design" in by_agent[AgentName.EXPERIMENT_DESIGNER.value].data
    assert "generated_code" in by_agent[AgentName.CODE_GENERATOR.value].data
    assert by_agent[AgentName.CRITIC.value].data["critic_iteration"] == 1
    assert by_agent[AgentName.WRITER.value].data["final_report"] == "# Final Report"

    for event in events:
        assert event.status == AgentStatus.COMPLETE.value
        assert "agent_statuses" in event.data


async def test_runner_publishes_error_event_on_agent_failure(tmp_path):
    from app.core.llm import LLMError

    async def _fake_arxiv(*_a, **_kw):
        return []

    async def _fake_s2(*_a, **_kw):
        return []

    async def _fake_crossref(*_a, **_kw):
        return []

    async def _fake_openalex(*_a, **_kw):
        return []

    async def _fake_review(**_kwargs):
        return '```json\n{"paper_notes": [], "literature_review": "", "research_gaps": ""}\n```'

    async def _failing_design(**_kwargs):
        raise LLMError("Could not reach Ollama at http://localhost:11434. Is it running?")

    import pytest

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(lit_scout, "search_arxiv", _fake_arxiv)
        mp.setattr(lit_scout, "search_semantic_scholar", _fake_s2)
        mp.setattr(lit_scout, "search_crossref", _fake_crossref)
        mp.setattr(lit_scout, "search_openalex", _fake_openalex)
        mp.setattr(lit_scout, "store_papers", lambda *_a, **_kw: None)
        mp.setattr(literature_reviewer, "call_llm", _fake_review)
        mp.setattr(experiment_designer, "call_llm", _failing_design)

        settings = Settings(checkpoint_db_path=str(Path(tmp_path) / "checkpoints.sqlite"))
        run_id = "run-runner-error-test"
        event_bus.register(run_id)

        await execute_research_run(run_id, "topic", 1, settings)
        events = await _drain(run_id)

    # lit_scout succeeds, literature_reviewer succeeds, then experiment_designer errors
    assert len(events) == 3
    error_event = events[-1]
    assert error_event.agent == AgentName.EXPERIMENT_DESIGNER.value
    assert error_event.status == AgentStatus.ERROR.value
    assert "Ollama" in error_event.message
