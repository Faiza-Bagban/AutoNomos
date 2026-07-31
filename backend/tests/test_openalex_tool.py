import pytest

from app.agents.tools import openalex_tool
from app.agents.tools.exceptions import OpenAlexError


class _FakeResponse:
    def __init__(self, status_code, json_data=None, text=""):
        self.status_code = status_code
        self._json_data = json_data
        self.text = text

    def json(self):
        if self._json_data is None:
            raise ValueError("no JSON body")
        return self._json_data


class _FakeAsyncClient:
    def __init__(self, response):
        self._response = response
        self.last_params = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return False

    async def get(self, _url, params=None):
        self.last_params = params
        return self._response


def _patch_client(monkeypatch, response):
    fake = _FakeAsyncClient(response)
    monkeypatch.setattr(openalex_tool.httpx, "AsyncClient", lambda **_kwargs: fake)
    return fake


def _real_shaped_item(**overrides):
    """Mirrors the actual OpenAlex response shape confirmed via a live API call."""
    item = {
        "title": "DCdetector: Dual Attention Contrastive Representation Learning",
        "doi": "https://doi.org/10.1145/3580305.3599295",
        "publication_year": 2023,
        "authorships": [
            {"author": {"display_name": "Yiyuan Yang"}},
            {"author": {"display_name": "Chaoli Zhang"}},
        ],
        "primary_location": {
            "landing_page_url": "https://doi.org/10.1145/3580305.3599295",
            "source": {"display_name": "Proceedings of the 29th ACM SIGKDD Conference"},
        },
        "open_access": {"is_oa": False, "oa_status": "closed", "oa_url": None},
        "cited_by_count": 276,
        "concepts": [{"display_name": "Anomaly detection"}, {"display_name": "Computer science"}],
        "abstract_inverted_index": {"Time": [0], "series": [1], "anomaly": [2]},
    }
    item.update(overrides)
    return item


async def test_success_maps_results_to_papers(monkeypatch):
    payload = {"results": [_real_shaped_item()]}
    _patch_client(monkeypatch, _FakeResponse(200, json_data=payload))

    papers = await openalex_tool.search_openalex(
        "topic", max_results=5, base_url="https://api.openalex.org/works", mailto="test@example.org"
    )

    assert len(papers) == 1
    paper = papers[0]
    assert paper["title"].startswith("DCdetector")
    assert paper["authors"] == ["Yiyuan Yang", "Chaoli Zhang"]
    assert paper["abstract"] == "Time series anomaly"
    assert paper["source"] == "openalex"
    assert paper["published"] == "2023"
    assert paper["venue"] == "Proceedings of the 29th ACM SIGKDD Conference"
    assert paper["doi"] == "10.1145/3580305.3599295"
    assert paper["citation_count"] == 276
    assert paper["oa_status"] == "closed"
    assert paper["concepts"] == ["Anomaly detection", "Computer science"]
    assert "full_text_url" not in paper


async def test_sets_full_text_url_when_open_access(monkeypatch):
    item = _real_shaped_item(
        open_access={"is_oa": True, "oa_status": "green", "oa_url": "https://arxiv.org/pdf/x"}
    )
    _patch_client(monkeypatch, _FakeResponse(200, json_data={"results": [item]}))

    papers = await openalex_tool.search_openalex(
        "topic", max_results=5, base_url="https://api.openalex.org/works", mailto="test@example.org"
    )

    assert papers[0]["full_text_url"] == "https://arxiv.org/pdf/x"
    assert papers[0]["full_text_status"] == "available"


async def test_handles_missing_abstract_and_empty_authors(monkeypatch):
    item = _real_shaped_item(abstract_inverted_index=None, authorships=[])
    _patch_client(monkeypatch, _FakeResponse(200, json_data={"results": [item]}))

    papers = await openalex_tool.search_openalex(
        "topic", max_results=5, base_url="https://api.openalex.org/works", mailto="test@example.org"
    )

    assert papers[0]["abstract"] == ""
    assert papers[0]["authors"] == []


async def test_skips_items_without_a_title(monkeypatch):
    item = _real_shaped_item(title="")
    _patch_client(monkeypatch, _FakeResponse(200, json_data={"results": [item]}))

    papers = await openalex_tool.search_openalex(
        "topic", max_results=5, base_url="https://api.openalex.org/works", mailto="test@example.org"
    )

    assert papers == []


async def test_sends_mailto_param(monkeypatch):
    fake = _patch_client(monkeypatch, _FakeResponse(200, json_data={"results": []}))

    await openalex_tool.search_openalex(
        "topic", max_results=5, base_url="https://api.openalex.org/works", mailto="test@example.org"
    )

    assert fake.last_params["mailto"] == "test@example.org"


async def test_raises_on_non_200_status(monkeypatch):
    _patch_client(monkeypatch, _FakeResponse(500, text="server error"))

    with pytest.raises(OpenAlexError):
        await openalex_tool.search_openalex(
            "topic", max_results=5, base_url="https://api.openalex.org/works", mailto="test@example.org"
        )


async def test_raises_on_malformed_json(monkeypatch):
    _patch_client(monkeypatch, _FakeResponse(200, json_data=None))

    with pytest.raises(OpenAlexError):
        await openalex_tool.search_openalex(
            "topic", max_results=5, base_url="https://api.openalex.org/works", mailto="test@example.org"
        )


async def test_raises_on_network_error(monkeypatch):
    import httpx

    class _FailingClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc_info):
            return False

        async def get(self, *_a, **_kw):
            raise httpx.ConnectError("boom")

    monkeypatch.setattr(openalex_tool.httpx, "AsyncClient", lambda **_kwargs: _FailingClient())

    with pytest.raises(OpenAlexError):
        await openalex_tool.search_openalex(
            "topic", max_results=5, base_url="https://api.openalex.org/works", mailto="test@example.org"
        )
