from types import SimpleNamespace

from app.agents.tools import fulltext_tool


class _FakeResponse:
    def __init__(self, status_code, content=b"", headers=None):
        self.status_code = status_code
        self.content = content
        self.headers = headers or {}


class _FakeAsyncClient:
    def __init__(self, response):
        self._response = response

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return False

    async def get(self, _url, headers=None):
        return self._response


def _patch_client(monkeypatch, response):
    monkeypatch.setattr(fulltext_tool.httpx, "AsyncClient", lambda **_kwargs: _FakeAsyncClient(response))


async def test_returns_empty_for_empty_url():
    assert await fulltext_tool.fetch_full_text("", max_chars=1000, timeout=10.0) == ""


async def test_extracts_text_from_valid_pdf(monkeypatch):
    response = _FakeResponse(200, content=b"%PDF-fake-bytes", headers={"content-type": "application/pdf"})
    _patch_client(monkeypatch, response)

    fake_pages = [SimpleNamespace(extract_text=lambda: "Page one text. "), SimpleNamespace(extract_text=lambda: "Page two text.")]
    monkeypatch.setattr(
        fulltext_tool.pypdf, "PdfReader", lambda _bytes_io: SimpleNamespace(pages=fake_pages)
    )

    text = await fulltext_tool.fetch_full_text("https://example.org/x.pdf", max_chars=1000, timeout=10.0)

    assert text == "Page one text.  Page two text."


async def test_truncates_to_max_chars(monkeypatch):
    response = _FakeResponse(200, content=b"%PDF-fake-bytes", headers={"content-type": "application/pdf"})
    _patch_client(monkeypatch, response)

    fake_pages = [SimpleNamespace(extract_text=lambda: "x" * 5000)]
    monkeypatch.setattr(
        fulltext_tool.pypdf, "PdfReader", lambda _bytes_io: SimpleNamespace(pages=fake_pages)
    )

    text = await fulltext_tool.fetch_full_text("https://example.org/x.pdf", max_chars=100, timeout=10.0)

    assert len(text) == 100


async def test_returns_empty_on_non_200_status(monkeypatch):
    # e.g. a Cloudflare challenge page returned instead of the real PDF - confirmed
    # live against a real publisher URL (dl.acm.org).
    _patch_client(monkeypatch, _FakeResponse(403, content=b"<html>Just a moment...</html>"))

    text = await fulltext_tool.fetch_full_text("https://example.org/x.pdf", max_chars=1000, timeout=10.0)

    assert text == ""


async def test_returns_empty_on_non_pdf_content_type(monkeypatch):
    _patch_client(
        monkeypatch, _FakeResponse(200, content=b"<html></html>", headers={"content-type": "text/html"})
    )

    text = await fulltext_tool.fetch_full_text("https://example.org/x.pdf", max_chars=1000, timeout=10.0)

    assert text == ""


async def test_returns_empty_when_download_exceeds_size_cap(monkeypatch):
    oversized = b"x" * (fulltext_tool._MAX_DOWNLOAD_BYTES + 1)
    _patch_client(monkeypatch, _FakeResponse(200, content=oversized, headers={"content-type": "application/pdf"}))

    text = await fulltext_tool.fetch_full_text("https://example.org/x.pdf", max_chars=1000, timeout=10.0)

    assert text == ""


async def test_returns_empty_on_network_error(monkeypatch):
    import httpx

    class _FailingClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc_info):
            return False

        async def get(self, *_a, **_kw):
            raise httpx.ConnectError("boom")

    monkeypatch.setattr(fulltext_tool.httpx, "AsyncClient", lambda **_kwargs: _FailingClient())

    text = await fulltext_tool.fetch_full_text("https://example.org/x.pdf", max_chars=1000, timeout=10.0)

    assert text == ""


async def test_returns_empty_when_pdf_parsing_raises(monkeypatch):
    response = _FakeResponse(200, content=b"not actually a pdf", headers={"content-type": "application/pdf"})
    _patch_client(monkeypatch, response)

    def _raise(_bytes_io):
        raise ValueError("malformed PDF")

    monkeypatch.setattr(fulltext_tool.pypdf, "PdfReader", _raise)

    text = await fulltext_tool.fetch_full_text("https://example.org/x.pdf", max_chars=1000, timeout=10.0)

    assert text == ""
