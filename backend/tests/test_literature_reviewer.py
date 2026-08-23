import json

import pytest

from app.agents import literature_reviewer
from app.agents.errors import AgentExecutionError
from app.core.llm import LLMError
from app.schemas.state import AgentName, AgentStatus, Paper, initial_state


def _paper(title: str, full_text_url: str = "") -> Paper:
    paper = Paper(
        title=title,
        authors=["A. Author"],
        abstract=f"Abstract for {title}",
        url="http://x",
        source="arxiv",
        published="2024",
    )
    if full_text_url:
        paper["full_text_url"] = full_text_url
    return paper


async def _no_fulltext(*_a, **_kw):
    return ""


async def test_returns_early_with_empty_results_when_no_papers(monkeypatch):
    calls = []

    async def _fake_call_llm(**_kwargs):
        calls.append(1)
        return "{}"

    monkeypatch.setattr(literature_reviewer, "call_llm", _fake_call_llm)
    monkeypatch.setattr(literature_reviewer, "fetch_full_text", _no_fulltext)

    state = initial_state("run-1", "topic")
    result = await literature_reviewer.literature_reviewer_node(state)

    assert result["paper_notes"] == []
    assert result["literature_review"] == ""
    assert result["research_gaps"] == ""
    assert result["agent_statuses"][AgentName.LITERATURE_REVIEWER.value] == AgentStatus.COMPLETE.value
    assert calls == []  # never called the LLM with nothing to review


async def test_success_parses_notes_review_and_gaps(monkeypatch):
    payload = {
        "paper_notes": [
            {
                "paper_index": 1,
                "contribution": "A new method",
                "method": "Contrastive learning",
                "dataset_domain": "Time series",
                "key_result": "SOTA on benchmark X",
                "limitation": "Only synthetic data",
            }
        ],
        "literature_review": "Several works use contrastive objectives [1].",
        "research_gaps": "Both [1] and [2] rely only on synthetic datasets - no real-world validation exists yet.",
    }

    async def _fake_call_llm(**_kwargs):
        return "```json\n" + json.dumps(payload) + "\n```"

    monkeypatch.setattr(literature_reviewer, "call_llm", _fake_call_llm)
    monkeypatch.setattr(literature_reviewer, "fetch_full_text", _no_fulltext)

    state = initial_state("run-1", "topic")
    state["papers"] = [_paper("Paper One")]
    result = await literature_reviewer.literature_reviewer_node(state)

    assert len(result["paper_notes"]) == 1
    assert result["paper_notes"][0]["paper_index"] == 1
    assert result["paper_notes"][0]["contribution"] == "A new method"
    assert result["literature_review"] == "Several works use contrastive objectives [1]."
    assert result["agent_statuses"][AgentName.LITERATURE_REVIEWER.value] == AgentStatus.COMPLETE.value
    assert result["errors"] == []


async def test_gaps_section_references_specific_papers_not_just_restates_limitation(monkeypatch):
    """Structural/plumbing check: given a well-formed response whose research_gaps
    is genuine cross-paper analysis (not identical to any single paper's own stated
    limitation), the parsed state carries that distinction through correctly. Actual
    LLM reasoning quality can only be judged by a live run - this proves the parsing
    doesn't collapse or mangle that content.
    """
    limitation_text = "Only evaluated on one dataset."
    gaps_text = "Papers [1] and [2] share the same limitation ('only evaluated on one dataset') and neither tests cross-domain generalization - an unaddressed combination given [3] shows domain matters."
    payload = {
        "paper_notes": [
            {
                "paper_index": 1,
                "contribution": "x",
                "method": "x",
                "dataset_domain": "x",
                "key_result": "x",
                "limitation": limitation_text,
            }
        ],
        "literature_review": "synthesis",
        "research_gaps": gaps_text,
    }

    async def _fake_call_llm(**_kwargs):
        return json.dumps(payload)

    monkeypatch.setattr(literature_reviewer, "call_llm", _fake_call_llm)
    monkeypatch.setattr(literature_reviewer, "fetch_full_text", _no_fulltext)

    state = initial_state("run-1", "topic")
    state["papers"] = [_paper("Paper One")]
    result = await literature_reviewer.literature_reviewer_node(state)

    assert result["research_gaps"] == gaps_text
    assert result["research_gaps"] != limitation_text
    assert "[1]" in result["research_gaps"] and "[2]" in result["research_gaps"]


async def test_degrades_gracefully_on_unparseable_response(monkeypatch):
    async def _fake_call_llm(**_kwargs):
        return "I think the papers are pretty good overall, no real gaps to speak of."

    monkeypatch.setattr(literature_reviewer, "call_llm", _fake_call_llm)
    monkeypatch.setattr(literature_reviewer, "fetch_full_text", _no_fulltext)

    state = initial_state("run-1", "topic")
    state["papers"] = [_paper("Paper One")]
    result = await literature_reviewer.literature_reviewer_node(state)

    assert result["paper_notes"] == []
    assert result["research_gaps"] == ""
    assert "pretty good overall" in result["literature_review"]
    assert result["agent_statuses"][AgentName.LITERATURE_REVIEWER.value] == AgentStatus.COMPLETE.value
    assert any("unparseable" in error for error in result["errors"])


async def test_raises_agent_execution_error_on_llm_failure(monkeypatch):
    async def _fake_call_llm(**_kwargs):
        raise LLMError("boom")

    monkeypatch.setattr(literature_reviewer, "call_llm", _fake_call_llm)
    monkeypatch.setattr(literature_reviewer, "fetch_full_text", _no_fulltext)

    state = initial_state("run-1", "topic")
    state["papers"] = [_paper("Paper One")]
    with pytest.raises(AgentExecutionError) as exc_info:
        await literature_reviewer.literature_reviewer_node(state)

    assert exc_info.value.agent == AgentName.LITERATURE_REVIEWER.value


async def test_fetches_full_text_only_for_papers_with_a_url(monkeypatch):
    fetched_urls = []

    async def _fake_fetch(url, *_a, **_kw):
        fetched_urls.append(url)
        return "extracted full text content"

    captured_prompt = {}

    async def _fake_call_llm(**kwargs):
        captured_prompt["prompt"] = kwargs["prompt"]
        return '{"paper_notes": [], "literature_review": "x", "research_gaps": "y"}'

    monkeypatch.setattr(literature_reviewer, "fetch_full_text", _fake_fetch)
    monkeypatch.setattr(literature_reviewer, "call_llm", _fake_call_llm)

    state = initial_state("run-1", "topic")
    state["papers"] = [
        _paper("Has Full Text", full_text_url="https://example.org/a.pdf"),
        _paper("No Full Text"),
    ]
    await literature_reviewer.literature_reviewer_node(state)

    assert fetched_urls == ["https://example.org/a.pdf"]
    assert "extracted full text content" in captured_prompt["prompt"]


async def test_uses_per_agent_model_override(monkeypatch):
    from app.core.config import Settings

    captured = {}

    async def _fake_call_llm(**kwargs):
        captured["model"] = kwargs["model"]
        return '{"paper_notes": [], "literature_review": "x", "research_gaps": "y"}'

    monkeypatch.setattr(literature_reviewer, "call_llm", _fake_call_llm)
    monkeypatch.setattr(literature_reviewer, "fetch_full_text", _no_fulltext)
    monkeypatch.setattr(
        literature_reviewer,
        "get_settings",
        lambda: Settings(ollama_model="llama3.2:3b", literature_reviewer_model="llama3.1:8b"),
    )

    state = initial_state("run-1", "topic")
    state["papers"] = [_paper("Paper One")]
    await literature_reviewer.literature_reviewer_node(state)

    assert captured["model"] == "llama3.1:8b"
