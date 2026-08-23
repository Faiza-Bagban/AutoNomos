import asyncio
import zipfile
from io import BytesIO

import httpx
import pytest
from httpx import ASGITransport

from app.agents.graph import compiled_graph
from app.api import routes
from app.core.config import Settings, get_settings
from app.core.events import event_bus
from app.main import app
from app.schemas.api import AgentEvent
from app.schemas.state import initial_state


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


@pytest.fixture
def export_settings(tmp_path):
    """A Settings pointing at a scratch checkpoint db, wired in as the app's
    get_settings dependency for the duration of the test - so export_research's
    graph.aget_state() reads from the same file a test seeds via aupdate_state().
    """
    settings = Settings(checkpoint_db_path=str(tmp_path / "checkpoints.sqlite"))
    app.dependency_overrides[get_settings] = lambda: settings
    yield settings
    app.dependency_overrides.pop(get_settings, None)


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


async def test_export_404s_for_unknown_run(client, export_settings):
    response = await client.get("/api/research/does-not-exist/export")
    assert response.status_code == 404


async def test_export_returns_valid_zip_for_seeded_run(client, export_settings):
    """Doesn't run the real agents (slow, needs Ollama/network) - seeds the same
    LangGraph checkpoint db the export endpoint reads from directly, exactly like
    a real run's state would look after Lit Scout + Literature Reviewer complete.
    """
    run_id = "run-export-me"
    state = initial_state(run_id, "graph neural networks", target_journal="IEEE Transactions")
    state["papers"] = []
    state["literature_review"] = "A synthesis with no citations yet."

    async with compiled_graph(export_settings.checkpoint_db_path) as graph:
        await graph.aupdate_state({"configurable": {"thread_id": run_id}}, state)

    response = await client.get(f"/api/research/{run_id}/export")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    assert f'"autonomos-{run_id}.zip"' in response.headers["content-disposition"]

    with zipfile.ZipFile(BytesIO(response.content)) as zf:
        names = set(zf.namelist())
    assert "main.tex" in names
    assert "IEEEtran.cls" in names  # "IEEE Transactions" should select the IEEE template
