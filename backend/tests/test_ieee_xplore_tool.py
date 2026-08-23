"""These tests mock IEEE's documented response shape (developer.ieee.org), not a
confirmed real response - no API key was available to verify live. See the module
docstring in ieee_xplore_tool.py.
"""

import pytest

from app.agents.tools import ieee_xplore_tool
from app.agents.tools.exceptions import IeeeXploreError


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
    monkeypatch.setattr(ieee_xplore_tool.httpx, "AsyncClient", lambda **_kwargs: fake)
    return fake


async def test_returns_empty_without_a_key_and_makes_no_request(monkeypatch):
    def _fail_if_called(**_kwargs):
        raise AssertionError("should not construct an HTTP client when no API key is configured")

    monkeypatch.setattr(ieee_xplore_tool.httpx, "AsyncClient", _fail_if_called)

    papers = await ieee_xplore_tool.search_ieee_xplore(
        "topic", max_results=5, base_url="https://ieeexploreapi.ieee.org/api/v1/search/articles", api_key=""
    )

    assert papers == []


async def test_success_maps_results_to_papers(monkeypatch):
    payload = {
        "articles": [
            {
                "title": "A Networking Paper",
                "abstract": "an abstract",
                "authors": {"authors": [{"full_name": "Ada Lovelace"}]},
                "html_url": "https://ieeexplore.ieee.org/document/123",
                "publication_year": 2022,
                "publication_title": "IEEE Transactions on Networking",
                "doi": "10.1109/example.2022.1",
                "citing_paper_count": 12,
            }
        ]
    }
    _patch_client(monkeypatch, _FakeResponse(200, json_data=payload))

    papers = await ieee_xplore_tool.search_ieee_xplore(
        "topic", max_results=5, base_url="https://ieeexploreapi.ieee.org/api/v1/search/articles", api_key="fake-key"
    )

    assert len(papers) == 1
    paper = papers[0]
    assert paper["title"] == "A Networking Paper"
    assert paper["authors"] == ["Ada Lovelace"]
    assert paper["source"] == "ieee_xplore"
    assert paper["venue"] == "IEEE Transactions on Networking"
    assert paper["doi"] == "10.1109/example.2022.1"
    assert paper["citation_count"] == 12
    assert paper["full_text_status"] == "unavailable"


async def test_skips_items_without_a_title(monkeypatch):
    _patch_client(monkeypatch, _FakeResponse(200, json_data={"articles": [{"abstract": "x"}]}))

    papers = await ieee_xplore_tool.search_ieee_xplore(
        "topic", max_results=5, base_url="https://ieeexploreapi.ieee.org/api/v1/search/articles", api_key="fake-key"
    )

    assert papers == []


async def test_raises_on_non_200_status(monkeypatch):
    _patch_client(monkeypatch, _FakeResponse(403, text="invalid key"))

    with pytest.raises(IeeeXploreError):
        await ieee_xplore_tool.search_ieee_xplore(
            "topic", max_results=5, base_url="https://ieeexploreapi.ieee.org/api/v1/search/articles", api_key="bad"
        )


async def test_raises_on_malformed_json(monkeypatch):
    _patch_client(monkeypatch, _FakeResponse(200, json_data=None))

    with pytest.raises(IeeeXploreError):
        await ieee_xplore_tool.search_ieee_xplore(
            "topic", max_results=5, base_url="https://ieeexploreapi.ieee.org/api/v1/search/articles", api_key="key"
        )
