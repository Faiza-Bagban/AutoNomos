import pytest

from app.agents.tools import crossref_tool
from app.agents.tools.exceptions import CrossrefError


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
        self.calls = 0
        self.last_params = None
        self.last_headers = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return False

    async def get(self, _url, params=None, headers=None):
        self.calls += 1
        self.last_params = params
        self.last_headers = headers
        return self._response


def _patch_client(monkeypatch, response):
    fake = _FakeAsyncClient(response)
    monkeypatch.setattr(crossref_tool.httpx, "AsyncClient", lambda **_kwargs: fake)
    return fake


async def test_success_maps_results_to_papers(monkeypatch):
    payload = {
        "message": {
            "items": [
                {
                    "title": [" A Study of Time Series Anomaly Detection "],
                    "author": [{"given": "Ada", "family": "Lovelace"}],
                    "abstract": "<jats:p>An abstract with <jats:italic>tags</jats:italic>.</jats:p>",
                    "DOI": "10.1109/example.2024.1",
                    "URL": "https://doi.org/10.1109/example.2024.1",
                    "published": {"date-parts": [[2024, 3]]},
                    "container-title": ["IEEE Transactions on Example"],
                    "publisher": "IEEE",
                    "is-referenced-by-count": 42,
                }
            ]
        }
    }
    _patch_client(monkeypatch, _FakeResponse(200, json_data=payload))

    papers = await crossref_tool.search_crossref(
        "time series anomaly detection", max_results=5, base_url="https://api.crossref.org/works"
    )

    assert len(papers) == 1
    paper = papers[0]
    assert paper["title"] == "A Study of Time Series Anomaly Detection"
    assert paper["authors"] == ["Ada Lovelace"]
    assert paper["abstract"] == "An abstract with tags."
    assert paper["url"] == "https://doi.org/10.1109/example.2024.1"
    assert paper["source"] == "crossref"
    assert paper["published"] == "2024-3"
    assert paper["venue"] == "IEEE Transactions on Example"
    assert paper["doi"] == "10.1109/example.2024.1"
    assert paper["citation_count"] == 42


async def test_skips_items_without_a_title(monkeypatch):
    payload = {"message": {"items": [{"author": [], "DOI": "10.1/x"}]}}
    _patch_client(monkeypatch, _FakeResponse(200, json_data=payload))

    papers = await crossref_tool.search_crossref(
        "topic", max_results=5, base_url="https://api.crossref.org/works"
    )

    assert papers == []


async def test_handles_missing_abstract_and_authors_gracefully(monkeypatch):
    payload = {
        "message": {
            "items": [
                {"title": ["No Abstract Paper"], "DOI": "10.1/y", "URL": "https://doi.org/10.1/y"}
            ]
        }
    }
    _patch_client(monkeypatch, _FakeResponse(200, json_data=payload))

    papers = await crossref_tool.search_crossref(
        "topic", max_results=5, base_url="https://api.crossref.org/works"
    )

    assert len(papers) == 1
    assert papers[0]["abstract"] == ""
    assert papers[0]["authors"] == []
    assert papers[0]["venue"] == ""


async def test_sends_polite_pool_user_agent(monkeypatch):
    fake = _patch_client(monkeypatch, _FakeResponse(200, json_data={"message": {"items": []}}))

    await crossref_tool.search_crossref(
        "topic", max_results=5, base_url="https://api.crossref.org/works"
    )

    assert "AutoNomos" in fake.last_headers["User-Agent"]


async def test_raises_on_network_error(monkeypatch):
    import httpx

    class _FailingClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc_info):
            return False

        async def get(self, *_a, **_kw):
            raise httpx.ConnectError("boom")

    monkeypatch.setattr(crossref_tool.httpx, "AsyncClient", lambda **_kwargs: _FailingClient())

    with pytest.raises(CrossrefError):
        await crossref_tool.search_crossref(
            "topic", max_results=5, base_url="https://api.crossref.org/works"
        )


async def test_raises_on_non_200_status(monkeypatch):
    _patch_client(monkeypatch, _FakeResponse(500, text="server error"))

    with pytest.raises(CrossrefError):
        await crossref_tool.search_crossref(
            "topic", max_results=5, base_url="https://api.crossref.org/works"
        )


async def test_raises_on_malformed_json(monkeypatch):
    _patch_client(monkeypatch, _FakeResponse(200, json_data=None))

    with pytest.raises(CrossrefError):
        await crossref_tool.search_crossref(
            "topic", max_results=5, base_url="https://api.crossref.org/works"
        )
