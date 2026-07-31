import asyncio
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sse_starlette.sse import EventSourceResponse

from app.agents.runner import execute_research_run
from app.core.config import Settings, get_settings
from app.core.events import event_bus
from app.core.llm import is_ollama_reachable
from app.schemas.api import HealthResponse, ResearchRequest, ResearchRunCreated

router = APIRouter()

# run_id -> whether the run has ever been registered, so /events can 404 on unknown runs
_known_runs: set[str] = set()


@router.get("/health", response_model=HealthResponse)
async def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    return HealthResponse(llm_reachable=await is_ollama_reachable(settings.ollama_base_url))


@router.post("/research", response_model=ResearchRunCreated, status_code=202)
async def start_research(
    payload: ResearchRequest, settings: Settings = Depends(get_settings)
) -> ResearchRunCreated:
    run_id = str(uuid.uuid4())
    _known_runs.add(run_id)
    event_bus.register(run_id)

    asyncio.create_task(
        execute_research_run(
            run_id,
            payload.topic,
            payload.max_critic_iterations,
            settings,
            payload.high_impact_only,
            payload.target_journal,
        )
    )

    return ResearchRunCreated(run_id=run_id)


async def _stream_events(run_id: str):
    """Only discards the run on normal completion (the "done" sentinel), not on the
    client disconnecting (tab reload, flaky network, a free-tier host's proxy idle-
    timeout dropping a long-lived connection). A disconnect throws GeneratorExit into
    this generator at its current suspension point; re-raising it (instead of falling
    through to `else`) leaves the run's queue intact so the client can reconnect and
    keep watching a pipeline that's still running in the background.
    """
    queue = event_bus.get_queue(run_id)
    try:
        while True:
            item = await queue.get()
            if event_bus.is_done(item):
                yield {"event": "done", "data": "{}"}
                break
            yield {"event": "agent_update", "data": item.model_dump_json()}
    except GeneratorExit:
        raise
    else:
        event_bus.discard(run_id)
        _known_runs.discard(run_id)


@router.get("/research/{run_id}/events")
async def research_events(run_id: str):
    if run_id not in _known_runs:
        raise HTTPException(status_code=404, detail="Unknown run_id")

    if event_bus.get_queue(run_id) is None:
        raise HTTPException(status_code=410, detail="Run stream already closed")

    return EventSourceResponse(_stream_events(run_id))
