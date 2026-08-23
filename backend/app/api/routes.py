import asyncio
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from sse_starlette.sse import EventSourceResponse

from app.agents.graph import compiled_graph
from app.agents.runner import execute_research_run
from app.core.config import Settings, get_settings
from app.core.events import event_bus
from app.core.latex_templates import select_template
from app.core.latex_zip import build_export_zip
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


@router.get("/research/{run_id}/export")
async def export_research(run_id: str, settings: Settings = Depends(get_settings)) -> Response:
    """Returns a self-contained LaTeX .zip built from this run's LangGraph
    checkpoint - independent of `_known_runs`/the SSE event bus, so export still
    works after a backend restart (checkpoints are a persisted sqlite file;
    `_known_runs` and the event bus are not). Available as soon as Lit Scout has
    produced at least an empty papers list (i.e. the run has started); doesn't
    require the pipeline to have finished, since Introduction/Literature Review/
    References only depend on Lit Scout + Literature Reviewer's output.
    """
    async with compiled_graph(settings.checkpoint_db_path) as graph:
        snapshot = await graph.aget_state({"configurable": {"thread_id": run_id}})

    state = snapshot.values
    if not state:
        raise HTTPException(status_code=404, detail="Unknown run_id")

    template = select_template(state.get("target_journal", ""))
    zip_bytes = build_export_zip(state, template, settings.papers_prompt_limit)

    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="autonomos-{run_id}.zip"'},
    )
