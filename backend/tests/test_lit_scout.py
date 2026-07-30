from app.agents import lit_scout
from app.agents.tools.exceptions import ArxivSearchError, SemanticScholarError
from app.schemas.state import AgentName, AgentStatus, Paper, initial_state


def _paper(title: str, source: str, abstract: str = "abstract") -> Paper:
    return Paper(
        title=title, authors=["A. Author"], abstract=abstract, url="http://x", source=source, published="2024"
    )


async def _run(monkeypatch, arxiv_result, s2_result):
    async def _fake_arxiv(*_a, **_kw):
        if isinstance(arxiv_result, Exception):
            raise arxiv_result
        return arxiv_result

    async def _fake_s2(*_a, **_kw):
        if isinstance(s2_result, Exception):
            raise s2_result
        return s2_result

    monkeypatch.setattr(lit_scout, "search_arxiv", _fake_arxiv)
    monkeypatch.setattr(lit_scout, "search_semantic_scholar", _fake_s2)

    state = initial_state("run-1", "graph neural networks")
    return await lit_scout.lit_scout_node(state)


async def test_merges_and_dedupes_results_from_both_sources(monkeypatch):
    result = await _run(
        monkeypatch,
        arxiv_result=[_paper("Shared Title", "arxiv"), _paper("ArXiv Only", "arxiv")],
        s2_result=[_paper("shared title", "semantic_scholar"), _paper("S2 Only", "semantic_scholar")],
    )

    titles = {p["title"].lower() for p in result["papers"]}
    assert titles == {"shared title", "arxiv only", "s2 only"}
    assert result["agent_statuses"][AgentName.LIT_SCOUT.value] == AgentStatus.COMPLETE.value
    assert result["errors"] == []


async def test_degrades_gracefully_when_one_source_fails(monkeypatch):
    result = await _run(
        monkeypatch,
        arxiv_result=[_paper("Only ArXiv Paper", "arxiv")],
        s2_result=SemanticScholarError("rate limited"),
    )

    assert len(result["papers"]) == 1
    assert result["agent_statuses"][AgentName.LIT_SCOUT.value] == AgentStatus.COMPLETE.value
    assert len(result["errors"]) == 1
    assert "semantic_scholar" in result["errors"][0]


async def test_marks_error_status_when_both_sources_fail(monkeypatch):
    result = await _run(
        monkeypatch,
        arxiv_result=ArxivSearchError("boom"),
        s2_result=SemanticScholarError("boom"),
    )

    assert result["papers"] == []
    assert result["agent_statuses"][AgentName.LIT_SCOUT.value] == AgentStatus.ERROR.value
    assert len(result["errors"]) == 2
