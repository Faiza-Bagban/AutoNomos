from app.agents.tools import unpaywall_tool
from app.schemas.state import Paper


def _paper(title: str, doi: str = "") -> Paper:
    paper = Paper(
        title=title, authors=["A"], abstract="abstract", url="http://x", source="crossref", published="2024"
    )
    if doi:
        paper["doi"] = doi
    return paper


class _FakeResponse:
    def __init__(self, status_code, json_data=None):
        self.status_code = status_code
        self._json_data = json_data

    def json(self):
        if self._json_data is None:
            raise ValueError("no JSON body")
        return self._json_data


class _FakeAsyncClient:
    def __init__(self, responses_by_doi):
        self._responses_by_doi = responses_by_doi
        self.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return False

    async def get(self, url, params=None):
        self.calls.append((url, params))
        doi = url.removeprefix("https://api.unpaywall.org/v2/")
        return self._responses_by_doi[doi]


def _patch_client(monkeypatch, responses_by_doi):
    fake = _FakeAsyncClient(responses_by_doi)
    monkeypatch.setattr(unpaywall_tool.httpx, "AsyncClient", lambda **_kwargs: fake)
    return fake


async def test_is_a_noop_when_email_not_configured(monkeypatch):
    fake = _patch_client(monkeypatch, {})
    papers = [_paper("A Paper", doi="10.1/x")]

    result = await unpaywall_tool.enrich_with_unpaywall(papers, "https://api.unpaywall.org/v2", email="")

    assert result == papers
    assert fake.calls == []


async def test_marks_full_text_available_for_real_oa_paper(monkeypatch):
    payload = {
        "is_oa": True,
        "best_oa_location": {"url_for_pdf": "https://journals.plos.org/x.pdf", "url": "https://journals.plos.org/x"},
    }
    _patch_client(monkeypatch, {"10.1371/journal.pone.0000308": _FakeResponse(200, payload)})
    papers = [_paper("OA Paper", doi="10.1371/journal.pone.0000308")]

    result = await unpaywall_tool.enrich_with_unpaywall(
        papers, "https://api.unpaywall.org/v2", email="test@example.org"
    )

    assert result[0]["full_text_status"] == "available"
    assert result[0]["full_text_url"] == "https://journals.plos.org/x.pdf"


async def test_marks_unavailable_for_closed_paper(monkeypatch):
    payload = {"is_oa": False, "best_oa_location": None}
    _patch_client(monkeypatch, {"10.1109/x": _FakeResponse(200, payload)})
    papers = [_paper("Closed Paper", doi="10.1109/x")]

    result = await unpaywall_tool.enrich_with_unpaywall(
        papers, "https://api.unpaywall.org/v2", email="test@example.org"
    )

    assert result[0]["full_text_status"] == "unavailable"
    assert "full_text_url" not in result[0]


async def test_skips_papers_without_a_doi(monkeypatch):
    fake = _patch_client(monkeypatch, {})
    papers = [_paper("No DOI Paper")]

    result = await unpaywall_tool.enrich_with_unpaywall(
        papers, "https://api.unpaywall.org/v2", email="test@example.org"
    )

    assert result == papers
    assert fake.calls == []


async def test_degrades_gracefully_on_per_paper_failure(monkeypatch):
    _patch_client(monkeypatch, {"10.1/broken": _FakeResponse(500)})
    papers = [_paper("Broken Paper", doi="10.1/broken")]

    result = await unpaywall_tool.enrich_with_unpaywall(
        papers, "https://api.unpaywall.org/v2", email="test@example.org"
    )

    # Failure leaves the paper unenriched rather than raising - the whole run must
    # not fail just because one paper's Unpaywall lookup had a bad response.
    assert "full_text_status" not in result[0]


async def test_enriches_multiple_papers_concurrently(monkeypatch):
    _patch_client(
        monkeypatch,
        {
            "10.1/a": _FakeResponse(200, {"is_oa": False, "best_oa_location": None}),
            "10.1/b": _FakeResponse(200, {"is_oa": True, "best_oa_location": {"url_for_pdf": "http://y.pdf"}}),
        },
    )
    papers = [_paper("Paper A", doi="10.1/a"), _paper("Paper B", doi="10.1/b")]

    result = await unpaywall_tool.enrich_with_unpaywall(
        papers, "https://api.unpaywall.org/v2", email="test@example.org"
    )

    assert result[0]["full_text_status"] == "unavailable"
    assert result[1]["full_text_status"] == "available"
