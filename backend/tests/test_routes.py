import asyncio

import httpx
import pytest
from httpx import ASGITransport

from app.api import routes
from app.core.events import event_bus
from app.main import app
from app.schemas.api import AgentEvent


@pytest.fixture(autouse=True)
def _reset_known_runs():
    routes._known_runs.clear()
    yield
    routes._known_runs.clear()


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def test_start_research_returns_run_id(monkeypatch, client):
    async def _fake_execute(run_id, _topic, _max_iter, _settings, _high_impact_only=False, _target_journal=""):
        await event_bus.close(run_id)

    monkeypatch.setattr(routes, "execute_research_run", _fake_execute)

    response = await client.post(
        "/api/research", json={"topic": "quantum computing", "max_critic_iterations": 2}
    )

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "started"
    assert len(body["run_id"]) > 0


async def test_events_stream_404s_for_unknown_run(client):
    response = await client.get("/api/research/does-not-exist/events")
    assert response.status_code == 404


async def test_generator_discards_run_on_normal_completion():
    run_id = "run-normal-completion"
    routes._known_runs.add(run_id)
    event_bus.register(run_id)
    await event_bus.close(run_id)  # enqueues the "done" sentinel

    events = [item async for item in routes._stream_events(run_id)]

    assert events == [{"event": "done", "data": "{}"}]
    assert event_bus.get_queue(run_id) is None
    assert run_id not in routes._known_runs


async def test_generator_preserves_run_when_client_disconnects_before_done():
    """Regression test: abandoning the generator mid-stream (what a real client
    disconnect - tab reload, flaky network, a free-tier host's proxy idle-timeout -
    does via GeneratorExit) must not discard a pipeline that's still running."""

    run_id = "run-abandoned-mid-stream"
    routes._known_runs.add(run_id)
    event_bus.register(run_id)  # queue stays empty: run is still in-flight, no "done" yet

    gen = routes._stream_events(run_id)
    task = asyncio.ensure_future(gen.__anext__())
    await asyncio.sleep(0)  # let it reach the `await queue.get()` suspension point

    # Cancelling the in-flight __anext__() delivers an abnormal exit at that exact
    # suspension point - the same place a real disconnect's GeneratorExit lands.
    # Either way, the try/except/else in _stream_events must skip cleanup: only the
    # normal "done" completion path (proven by the test above) may discard the run.
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert event_bus.get_queue(run_id) is not None
    assert run_id in routes._known_runs
