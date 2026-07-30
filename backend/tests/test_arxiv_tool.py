from datetime import datetime, timezone
from types import SimpleNamespace

import arxiv
import pytest

from app.agents.tools import arxiv_tool
from app.agents.tools.exceptions import ArxivSearchError


def _fake_result(title: str, summary: str, author_names: list[str]) -> SimpleNamespace:
    return SimpleNamespace(
        title=title,
        summary=summary,
        authors=[SimpleNamespace(name=name) for name in author_names],
        entry_id=f"http://arxiv.org/abs/{title.lower().replace(' ', '-')}",
        published=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )


class _FakeClient:
    def __init__(self, results):
        self._results = results

    def results(self, _search):
        return iter(self._results)


async def test_search_arxiv_maps_results_to_papers(monkeypatch):
    fake_results = [_fake_result(" Test Paper ", " an abstract ", ["Ada Lovelace"])]
    monkeypatch.setattr(arxiv_tool.arxiv, "Client", lambda **_: _FakeClient(fake_results))

    papers = await arxiv_tool.search_arxiv("graph neural networks", max_results=5)

    assert len(papers) == 1
    paper = papers[0]
    assert paper["title"] == "Test Paper"
    assert paper["abstract"] == "an abstract"
    assert paper["authors"] == ["Ada Lovelace"]
    assert paper["source"] == "arxiv"
    assert paper["published"].startswith("2024-01-01")
    assert paper["venue"] == "arXiv preprint"


async def test_search_arxiv_wraps_arxiv_error(monkeypatch):
    def _raise(**_):
        raise arxiv.ArxivError("boom")

    monkeypatch.setattr(arxiv_tool.arxiv, "Client", _raise)

    with pytest.raises(ArxivSearchError):
        await arxiv_tool.search_arxiv("topic", max_results=5)


async def test_search_arxiv_wraps_unexpected_error(monkeypatch):
    def _raise(**_):
        raise RuntimeError("network exploded")

    monkeypatch.setattr(arxiv_tool.arxiv, "Client", _raise)

    with pytest.raises(ArxivSearchError):
        await arxiv_tool.search_arxiv("topic", max_results=5)
