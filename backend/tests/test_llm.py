from types import SimpleNamespace

import anthropic
import httpx
import pytest

from app.core import llm
from app.core.llm import LLMError, call_claude

_REQUEST = httpx.Request("POST", "https://api.anthropic.com/v1/messages")


def _fake_response(text: str):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)])


class _FakeMessages:
    def __init__(self, side_effects):
        self._side_effects = list(side_effects)
        self.calls = 0

    async def create(self, **_kwargs):
        self.calls += 1
        effect = self._side_effects.pop(0)
        if isinstance(effect, BaseException):
            raise effect
        return effect


class _FakeAnthropic:
    def __init__(self, messages: _FakeMessages):
        self.messages = messages


def _patch_client(monkeypatch, side_effects):
    fake_messages = _FakeMessages(side_effects)
    monkeypatch.setattr(llm.anthropic, "AsyncAnthropic", lambda **_: _FakeAnthropic(fake_messages))
    monkeypatch.setattr(llm.asyncio, "sleep", _no_sleep)
    return fake_messages


async def _no_sleep(_seconds):
    return None


async def test_call_claude_returns_text_on_success(monkeypatch):
    _patch_client(monkeypatch, [_fake_response(" hello world ")])

    result = await call_claude(api_key="key", model="claude-sonnet-4-6", system="sys", prompt="hi")

    assert result == "hello world"


async def test_call_claude_retries_on_rate_limit_then_succeeds(monkeypatch):
    rate_limit = anthropic.RateLimitError("slow down", response=httpx.Response(429, request=_REQUEST), body=None)
    fake = _patch_client(monkeypatch, [rate_limit, _fake_response("ok")])

    result = await call_claude(api_key="key", model="claude-sonnet-4-6", system="sys", prompt="hi")

    assert result == "ok"
    assert fake.calls == 2


async def test_call_claude_raises_after_exhausting_retries(monkeypatch):
    rate_limit = anthropic.RateLimitError("slow down", response=httpx.Response(429, request=_REQUEST), body=None)
    _patch_client(monkeypatch, [rate_limit, rate_limit, rate_limit])

    with pytest.raises(LLMError):
        await call_claude(api_key="key", model="claude-sonnet-4-6", system="sys", prompt="hi")


async def test_call_claude_raises_on_non_retryable_status_error(monkeypatch):
    bad_request = anthropic.BadRequestError(
        "bad request", response=httpx.Response(400, request=_REQUEST), body=None
    )
    _patch_client(monkeypatch, [bad_request])

    with pytest.raises(LLMError):
        await call_claude(api_key="key", model="claude-sonnet-4-6", system="sys", prompt="hi")


async def test_call_claude_raises_on_empty_response(monkeypatch):
    _patch_client(monkeypatch, [_fake_response("   ")])

    with pytest.raises(LLMError):
        await call_claude(api_key="key", model="claude-sonnet-4-6", system="sys", prompt="hi")


async def test_call_claude_raises_when_api_key_missing():
    with pytest.raises(LLMError):
        await call_claude(api_key="", model="claude-sonnet-4-6", system="sys", prompt="hi")
