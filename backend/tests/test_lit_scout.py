from app.agents import lit_scout
from app.agents.tools.exceptions import ArxivSearchError, CrossrefError, OpenAlexError, SemanticScholarError
from app.schemas.state import AgentName, AgentStatus, Paper, initial_state


def _paper(title: str, source: str, abstract: str = "abstract", venue: str = "", **extra) -> Paper:
    paper = Paper(
        title=title,
        authors=["A. Author"],
        abstract=abstract,
        url="http://x",
        source=source,
        published="2024",
        venue=venue,
    )
    paper.update(extra)
    return paper


async def _identity_unpaywall(papers, *_a, **_kw):
    return papers


async def _run(
    monkeypatch,
    arxiv_result=(),
    s2_result=(),
    crossref_result=(),
    openalex_result=(),
    store_papers=None,
    unpaywall=None,
    high_impact_only=False,
):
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

    async def _fake_openalex(*_a, **_kw):
        if isinstance(openalex_result, Exception):
            raise openalex_result
        return openalex_result

    monkeypatch.setattr(lit_scout, "search_arxiv", _fake_arxiv)
    monkeypatch.setattr(lit_scout, "search_semantic_scholar", _fake_s2)
    monkeypatch.setattr(lit_scout, "search_crossref", _fake_crossref)
    monkeypatch.setattr(lit_scout, "search_openalex", _fake_openalex)
    monkeypatch.setattr(lit_scout, "enrich_with_unpaywall", unpaywall or _identity_unpaywall)
    # Real store_papers hits disk (and downloads an embedding model on first use) -
    # mocked by default so these tests stay fast/isolated; test_vector_store.py
    # covers the real implementation.
    monkeypatch.setattr(lit_scout, "store_papers", store_papers or (lambda *_a, **_kw: None))

    state = initial_state("run-1", "graph neural networks", high_impact_only=high_impact_only)
    return await lit_scout.lit_scout_node(state)


async def test_merges_and_dedupes_results_from_all_four_sources(monkeypatch):
    result = await _run(
        monkeypatch,
        arxiv_result=[_paper("Shared Title", "arxiv"), _paper("ArXiv Only", "arxiv")],
        s2_result=[_paper("shared title", "semantic_scholar"), _paper("S2 Only", "semantic_scholar")],
        crossref_result=[_paper("Crossref Only", "crossref")],
        openalex_result=[_paper("OpenAlex Only", "openalex")],
    )

    titles = {p["title"].lower() for p in result["papers"]}
    assert titles == {"shared title", "arxiv only", "s2 only", "crossref only", "openalex only"}
    assert result["agent_statuses"][AgentName.LIT_SCOUT.value] == AgentStatus.COMPLETE.value
    assert result["errors"] == []


async def test_merge_prefers_non_empty_venue_and_abstract_on_duplicate(monkeypatch):
    result = await _run(
        monkeypatch,
        arxiv_result=[_paper("Same Paper", "arxiv", abstract="", venue="")],
        crossref_result=[_paper("same paper", "crossref", abstract="a real abstract", venue="IEEE Xplore")],
    )

    assert len(result["papers"]) == 1
    merged = result["papers"][0]
    assert merged["abstract"] == "a real abstract"
    assert merged["venue"] == "IEEE Xplore"


async def test_dedupes_by_doi_even_when_titles_differ_slightly(monkeypatch):
    result = await _run(
        monkeypatch,
        crossref_result=[_paper("A Study of Foo (Extended)", "crossref", doi="10.1/xyz")],
        openalex_result=[_paper("A Study of Foo Extended", "openalex", doi="10.1/XYZ", citation_count=50)],
    )

    assert len(result["papers"]) == 1
    assert result["papers"][0]["citation_count"] == 50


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
        crossref_result=CrossrefError("service unavailable"),
    )

    assert len(result["papers"]) == 1
    assert result["agent_statuses"][AgentName.LIT_SCOUT.value] == AgentStatus.COMPLETE.value
    assert any("crossref" in error for error in result["errors"])


async def test_degrades_gracefully_when_openalex_fails(monkeypatch):
    result = await _run(
        monkeypatch,
        arxiv_result=[_paper("Only ArXiv Paper", "arxiv")],
        openalex_result=OpenAlexError("service unavailable"),
    )

    assert len(result["papers"]) == 1
    assert result["agent_statuses"][AgentName.LIT_SCOUT.value] == AgentStatus.COMPLETE.value
    assert any("openalex" in error for error in result["errors"])


async def test_marks_error_status_when_all_sources_fail(monkeypatch):
    result = await _run(
        monkeypatch,
        arxiv_result=ArxivSearchError("boom"),
        s2_result=SemanticScholarError("boom"),
        crossref_result=CrossrefError("boom"),
        openalex_result=OpenAlexError("boom"),
    )

    assert result["papers"] == []
    assert result["agent_statuses"][AgentName.LIT_SCOUT.value] == AgentStatus.ERROR.value
    assert len(result["errors"]) == 4


async def test_degrades_gracefully_when_vector_store_persistence_fails(monkeypatch):
    def _failing_store(*_a, **_kw):
        raise RuntimeError("disk full")

    result = await _run(
        monkeypatch,
        arxiv_result=[_paper("A Paper", "arxiv")],
        store_papers=_failing_store,
    )

    # Persistence is best-effort - a failure there must not affect the papers
    # returned to the rest of the pipeline, nor flip the node to ERROR status.
    assert len(result["papers"]) == 1
    assert result["agent_statuses"][AgentName.LIT_SCOUT.value] == AgentStatus.COMPLETE.value
    assert any("vector_store" in error for error in result["errors"])


async def test_degrades_gracefully_when_unpaywall_enrichment_raises(monkeypatch):
    async def _failing_unpaywall(*_a, **_kw):
        raise RuntimeError("network exploded")

    result = await _run(
        monkeypatch,
        arxiv_result=[_paper("A Paper", "arxiv", doi="10.1/x")],
        unpaywall=_failing_unpaywall,
    )

    assert len(result["papers"]) == 1
    assert result["agent_statuses"][AgentName.LIT_SCOUT.value] == AgentStatus.COMPLETE.value
    assert any("unpaywall" in error for error in result["errors"])


async def test_tags_high_impact_for_top_quartile_by_citation_count(monkeypatch):
    papers = [_paper(f"Paper {i}", "openalex", citation_count=count) for i, count in enumerate([1, 10, 50, 100])]

    result = await _run(monkeypatch, openalex_result=papers)

    by_count = {p["citation_count"]: p.get("high_impact") for p in result["papers"]}
    assert by_count[100] is True
    assert by_count[1] is False


async def test_leaves_high_impact_untagged_when_too_few_papers_have_citation_data(monkeypatch):
    result = await _run(
        monkeypatch,
        arxiv_result=[_paper("No Citation Data Paper", "arxiv")],  # arxiv papers have no citation_count
    )

    assert "high_impact" not in result["papers"][0]


async def test_high_impact_only_filters_out_non_high_impact_papers(monkeypatch):
    papers = [_paper(f"Paper {i}", "openalex", citation_count=count) for i, count in enumerate([1, 10, 50, 100])]

    result = await _run(monkeypatch, openalex_result=papers, high_impact_only=True)

    assert len(result["papers"]) < 4
    assert all(p.get("high_impact") is True for p in result["papers"])


async def test_high_impact_only_records_informational_error_when_it_zeroes_out_results(monkeypatch):
    # Only one paper, no citation data at all -> nothing can be tagged high_impact.
    result = await _run(
        monkeypatch,
        arxiv_result=[_paper("Only Paper", "arxiv")],
        high_impact_only=True,
    )

    assert result["papers"] == []
    # Filtering to zero must not be confused with "every source failed".
    assert result["agent_statuses"][AgentName.LIT_SCOUT.value] == AgentStatus.COMPLETE.value
    assert any("high_impact_only" in error for error in result["errors"])


async def test_tags_acm_papers_without_full_text_as_source_limited(monkeypatch):
    result = await _run(
        monkeypatch,
        crossref_result=[_paper("An ACM Paper", "crossref", doi="10.1145/1234.5678")],
    )

    assert result["papers"][0]["full_text_status"] == "source_limited:no_full_text_access"


async def test_does_not_override_acm_paper_that_unpaywall_actually_found(monkeypatch):
    async def _fake_unpaywall(papers, *_a, **_kw):
        for paper in papers:
            paper["full_text_url"] = "https://example.org/oa-copy.pdf"
            paper["full_text_status"] = "available"
        return papers

    result = await _run(
        monkeypatch,
        crossref_result=[_paper("An ACM Paper With Green OA", "crossref", doi="10.1145/1234.5678")],
        unpaywall=_fake_unpaywall,
    )

    assert result["papers"][0]["full_text_status"] == "available"
