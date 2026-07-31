import pytest

from app.agents.tools import semantic_scholar_tool
from app.agents.tools.exceptions import SemanticScholarError


class _FakeResponse:
    def __init__(self, status_code, json_data=None, headers=None, text=""):
        self.status_code = status_code
        self._json_data = json_data
        self.headers = headers or {}
        self.text = text

    def json(self):
        if self._json_data is None:
            raise ValueError("no JSON body")
        return self._json_data


class _FakeAsyncClient:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return False

    async def get(self, *_args, **_kwargs):
        self.calls += 1
        return self._responses.pop(0)


def _patch_client(monkeypatch, responses):
    fake = _FakeAsyncClient(responses)
    monkeypatch.setattr(semantic_scholar_tool.httpx, "AsyncClient", lambda **_: fake)
    return fake


async def _no_sleep(_seconds):
    return None


async def test_success_maps_results_to_papers(monkeypatch):
    payload = {
        "data": [
            {
                "title": " GNNs for Drug Discovery ",
                "abstract": " an abstract ",
                "authors": [{"name": "Grace Hopper"}],
                "url": "https://semanticscholar.org/paper/abc",
                "year": 2023,
                "venue": "NeurIPS",
                "citationCount": 88,
                "externalIds": {"DOI": "10.1000/example"},
            }
        ]
    }
    _patch_client(monkeypatch, [_FakeResponse(200, json_data=payload)])

    papers = await semantic_scholar_tool.search_semantic_scholar(
        "graph neural networks", max_results=5, base_url="https://api.example.com/graph/v1"
    )

    assert len(papers) == 1
    assert papers[0]["title"] == "GNNs for Drug Discovery"
    assert papers[0]["source"] == "semantic_scholar"
    assert papers[0]["published"] == "2023"
    assert papers[0]["venue"] == "NeurIPS"
    assert papers[0]["citation_count"] == 88
    assert papers[0]["doi"] == "10.1000/example"


async def test_retries_once_after_429_then_succeeds(monkeypatch):
    monkeypatch.setattr(semantic_scholar_tool.asyncio, "sleep", _no_sleep)
    fake = _patch_client(
        monkeypatch,
        [
            _FakeResponse(429, headers={"retry-after": "1"}),
            _FakeResponse(200, json_data={"data": []}),
        ],
    )

    papers = await semantic_scholar_tool.search_semantic_scholar(
        "topic", max_results=5, base_url="https://api.example.com/graph/v1"
    )

    assert papers == []
    assert fake.calls == 2


async def test_raises_after_exhausting_retries_on_429(monkeypatch):
    monkeypatch.setattr(semantic_scholar_tool.asyncio, "sleep", _no_sleep)
    _patch_client(monkeypatch, [_FakeResponse(429), _FakeResponse(429)])

    with pytest.raises(SemanticScholarError):
        await semantic_scholar_tool.search_semantic_scholar(
            "topic", max_results=5, base_url="https://api.example.com/graph/v1"
        )


async def test_raises_on_non_200_status(monkeypatch):
    _patch_client(monkeypatch, [_FakeResponse(500, text="server error")])

    with pytest.raises(SemanticScholarError):
        await semantic_scholar_tool.search_semantic_scholar(
            "topic", max_results=5, base_url="https://api.example.com/graph/v1"
        )


async def test_raises_on_malformed_json(monkeypatch):
    _patch_client(monkeypatch, [_FakeResponse(200, json_data=None)])

    with pytest.raises(SemanticScholarError):
        await semantic_scholar_tool.search_semantic_scholar(
            "topic", max_results=5, base_url="https://api.example.com/graph/v1"
        )
