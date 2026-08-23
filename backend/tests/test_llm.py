from types import SimpleNamespace

import ollama
import pytest

from app.core import llm
from app.core.llm import LLMError, call_llm, is_ollama_reachable


def _fake_response(text: str):
    return SimpleNamespace(message=SimpleNamespace(content=text))


class _FakeAsyncClient:
    def __init__(self, side_effects=None, list_effect=None):
        self._side_effects = list(side_effects or [])
        self._list_effect = list_effect
        self.calls = 0

    async def chat(self, **_kwargs):
        self.calls += 1
        effect = self._side_effects.pop(0)
        if isinstance(effect, BaseException):
            raise effect
        return effect

    async def list(self):
        if isinstance(self._list_effect, BaseException):
            raise self._list_effect
        return self._list_effect


def _patch_client(monkeypatch, side_effects=None, list_effect=None):
    fake = _FakeAsyncClient(side_effects, list_effect)
    monkeypatch.setattr(llm.ollama, "AsyncClient", lambda **_kwargs: fake)
    monkeypatch.setattr(llm.asyncio, "sleep", _no_sleep)
    return fake


async def _no_sleep(_seconds):
    return None


async def test_call_llm_returns_text_on_success(monkeypatch):
    _patch_client(monkeypatch, [_fake_response(" hello world ")])

    result = await call_llm(base_url="http://localhost:11434", model="llama3.1:8b", system="sys", prompt="hi")

    assert result == "hello world"


async def test_call_llm_retries_on_connection_error_then_succeeds(monkeypatch):
    fake = _patch_client(monkeypatch, [ConnectionError("not up yet"), _fake_response("ok")])

    result = await call_llm(base_url="http://localhost:11434", model="llama3.1:8b", system="sys", prompt="hi")

    assert result == "ok"
    assert fake.calls == 2


async def test_call_llm_raises_after_exhausting_retries(monkeypatch):
    _patch_client(monkeypatch, [ConnectionError("down"), ConnectionError("still down")])

    with pytest.raises(LLMError):
        await call_llm(base_url="http://localhost:11434", model="llama3.1:8b", system="sys", prompt="hi")


async def test_call_llm_raises_clear_error_on_missing_model(monkeypatch):
    not_found = ollama.ResponseError("model 'llama3.1:8b' not found", status_code=404)
    _patch_client(monkeypatch, [not_found])

    with pytest.raises(LLMError, match="not pulled"):
        await call_llm(base_url="http://localhost:11434", model="llama3.1:8b", system="sys", prompt="hi")


async def test_call_llm_raises_on_other_response_error(monkeypatch):
    server_error = ollama.ResponseError("internal error", status_code=500)
    _patch_client(monkeypatch, [server_error])

    with pytest.raises(LLMError):
        await call_llm(base_url="http://localhost:11434", model="llama3.1:8b", system="sys", prompt="hi")


async def test_call_llm_raises_on_empty_response(monkeypatch):
    _patch_client(monkeypatch, [_fake_response("   ")])

    with pytest.raises(LLMError):
        await call_llm(base_url="http://localhost:11434", model="llama3.1:8b", system="sys", prompt="hi")


async def test_is_ollama_reachable_true_when_server_responds(monkeypatch):
    _patch_client(monkeypatch, list_effect={"models": []})

    assert await is_ollama_reachable("http://localhost:11434") is True


async def test_is_ollama_reachable_false_when_unreachable(monkeypatch):
    _patch_client(monkeypatch, list_effect=ConnectionError("down"))

    assert await is_ollama_reachable("http://localhost:11434") is False
