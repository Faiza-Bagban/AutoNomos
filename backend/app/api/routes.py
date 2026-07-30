import asyncio
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sse_starlette.sse import EventSourceResponse

from app.agents.runner import execute_research_run
from app.core.config import Settings, get_settings
from app.core.events import event_bus
from app.schemas.api import HealthResponse, ResearchRequest, ResearchRunCreated

router = APIRouter()

# run_id -> whether the run has ever been registered, so /events can 404 on unknown runs
_known_runs: set[str] = set()


@router.get("/health", response_model=HealthResponse)
async def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    return HealthResponse(anthropic_key_configured=bool(settings.anthropic_api_key))


@router.post("/research", response_model=ResearchRunCreated, status_code=202)
async def start_research(
    payload: ResearchRequest, settings: Settings = Depends(get_settings)
) -> ResearchRunCreated:
    run_id = str(uuid.uuid4())
    _known_runs.add(run_id)
    event_bus.register(run_id)

    asyncio.create_task(
        execute_research_run(run_id, payload.topic, payload.max_critic_iterations, settings)
    )

    return ResearchRunCreated(run_id=run_id)


@router.get("/research/{run_id}/events")
async def research_events(run_id: str):
    if run_id not in _known_runs:
        raise HTTPException(status_code=404, detail="Unknown run_id")

    queue = event_bus.get_queue(run_id)
    if queue is None:
        raise HTTPException(status_code=410, detail="Run stream already closed")

    async def event_generator():
        try:
            while True:
                item = await queue.get()
                if event_bus.is_done(item):
                    yield {"event": "done", "data": "{}"}
                    break
                yield {"event": "agent_update", "data": item.model_dump_json()}
        finally:
            event_bus.discard(run_id)
            _known_runs.discard(run_id)

    return EventSourceResponse(event_generator())
