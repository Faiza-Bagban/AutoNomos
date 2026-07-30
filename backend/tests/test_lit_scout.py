from app.agents import lit_scout
from app.agents.tools.exceptions import ArxivSearchError, CrossrefError, SemanticScholarError
from app.schemas.state import AgentName, AgentStatus, Paper, initial_state


def _paper(title: str, source: str, abstract: str = "abstract", venue: str = "") -> Paper:
    return Paper(
        title=title,
        authors=["A. Author"],
        abstract=abstract,
        url="http://x",
        source=source,
        published="2024",
        venue=venue,
    )


async def _run(monkeypatch, arxiv_result, s2_result, crossref_result=(), store_papers=None):
    async def _fake_arxiv(*_a, **_kw):
        if isinstance(arxiv_result, Exception):
            raise arxiv_result
        return arxiv_result

    async def _fake_s2(*_a, **_kw):
        if isinstance(s2_result, Exception):
            raise s2_result
        return s2_result

    async def _fake_crossref(*_a, **_kw):
        if isinstance(crossref_result, Exception):
            raise crossref_result
        return crossref_result

    monkeypatch.setattr(lit_scout, "search_arxiv", _fake_arxiv)
    monkeypatch.setattr(lit_scout, "search_semantic_scholar", _fake_s2)
    monkeypatch.setattr(lit_scout, "search_crossref", _fake_crossref)
    # Real store_papers hits disk (and downloads an embedding model on first use) -
    # mocked by default so these tests stay fast/isolated; test_vector_store.py
    # covers the real implementation.
    monkeypatch.setattr(lit_scout, "store_papers", store_papers or (lambda *_a, **_kw: None))

    state = initial_state("run-1", "graph neural networks")
    return await lit_scout.lit_scout_node(state)


async def test_merges_and_dedupes_results_from_all_three_sources(monkeypatch):
    result = await _run(
        monkeypatch,
        arxiv_result=[_paper("Shared Title", "arxiv"), _paper("ArXiv Only", "arxiv")],
        s2_result=[_paper("shared title", "semantic_scholar"), _paper("S2 Only", "semantic_scholar")],
        crossref_result=[_paper("Crossref Only", "crossref")],
    )

    titles = {p["title"].lower() for p in result["papers"]}
    assert titles == {"shared title", "arxiv only", "s2 only", "crossref only"}
    assert result["agent_statuses"][AgentName.LIT_SCOUT.value] == AgentStatus.COMPLETE.value
    assert result["errors"] == []


async def test_merge_prefers_non_empty_venue_and_abstract_on_duplicate(monkeypatch):
    result = await _run(
        monkeypatch,
        arxiv_result=[_paper("Same Paper", "arxiv", abstract="", venue="")],
        s2_result=[],
        crossref_result=[_paper("same paper", "crossref", abstract="a real abstract", venue="IEEE Xplore")],
    )

    assert len(result["papers"]) == 1
    merged = result["papers"][0]
    assert merged["abstract"] == "a real abstract"
    assert merged["venue"] == "IEEE Xplore"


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


async def test_degrades_gracefully_when_crossref_fails(monkeypatch):
    result = await _run(
        monkeypatch,
        arxiv_result=[_paper("Only ArXiv Paper", "arxiv")],
        s2_result=[],
        crossref_result=CrossrefError("service unavailable"),
    )

    assert len(result["papers"]) == 1
    assert result["agent_statuses"][AgentName.LIT_SCOUT.value] == AgentStatus.COMPLETE.value
    assert any("crossref" in error for error in result["errors"])


async def test_marks_error_status_when_all_three_sources_fail(monkeypatch):
    result = await _run(
        monkeypatch,
        arxiv_result=ArxivSearchError("boom"),
        s2_result=SemanticScholarError("boom"),
        crossref_result=CrossrefError("boom"),
    )

    assert result["papers"] == []
    assert result["agent_statuses"][AgentName.LIT_SCOUT.value] == AgentStatus.ERROR.value
    assert len(result["errors"]) == 3


async def test_degrades_gracefully_when_vector_store_persistence_fails(monkeypatch):
    def _failing_store(*_a, **_kw):
        raise RuntimeError("disk full")

    result = await _run(
        monkeypatch,
        arxiv_result=[_paper("A Paper", "arxiv")],
        s2_result=[],
        store_papers=_failing_store,
    )

    # Persistence is best-effort - a failure there must not affect the papers
    # returned to the rest of the pipeline, nor flip the node to ERROR status.
    assert len(result["papers"]) == 1
    assert result["agent_statuses"][AgentName.LIT_SCOUT.value] == AgentStatus.COMPLETE.value
    assert any("vector_store" in error for error in result["errors"])
