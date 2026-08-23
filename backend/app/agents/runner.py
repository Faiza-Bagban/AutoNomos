"""Executes the compiled graph for a run and publishes AgentEvents as nodes complete."""

import logging

from app.agents.errors import AgentExecutionError
from app.agents.graph import compiled_graph
from app.core.events import event_bus
from app.core.config import Settings
from app.schemas.api import AgentEvent
from app.schemas.state import AgentName, AgentStatus, initial_state

logger = logging.getLogger(__name__)

# Which state fields carry a node's actual output, beyond agent_statuses (always included)
# - streamed to the frontend so the pipeline visualizer can show real content as it arrives,
# not just a status dot.
_CONTENT_FIELDS: dict[str, tuple[str, ...]] = {
    AgentName.LIT_SCOUT.value: ("papers",),
    AgentName.LITERATURE_REVIEWER.value: ("paper_notes", "literature_review", "research_gaps"),
    AgentName.EXPERIMENT_DESIGNER.value: ("experiment_design",),
    AgentName.CODE_GENERATOR.value: ("generated_code",),
    AgentName.CRITIC.value: ("critic_feedback", "critic_iteration"),
    AgentName.WRITER.value: ("final_report",),
}


async def execute_research_run(
    run_id: str,
    topic: str,
    max_critic_iterations: int,
    settings: Settings,
    high_impact_only: bool = False,
    target_journal: str = "",
) -> None:
    state = initial_state(run_id, topic, max_critic_iterations, high_impact_only, target_journal)
    config = {"configurable": {"thread_id": run_id}}

    try:
        async with compiled_graph(settings.checkpoint_db_path) as graph:
            async for update in graph.astream(state, config=config, stream_mode="updates"):
                for node_name, partial_state in update.items():
                    wanted = ("agent_statuses", *_CONTENT_FIELDS.get(node_name, ()))
                    await event_bus.publish(
                        AgentEvent(
                            run_id=run_id,
                            agent=node_name,
                            status=AgentStatus.COMPLETE.value,
                            data={k: v for k, v in partial_state.items() if k in wanted},
                        )
                    )
    except AgentExecutionError as exc:
        logger.exception("Research run %s failed in %s", run_id, exc.agent)
        await event_bus.publish(
            AgentEvent(
                run_id=run_id,
                agent=exc.agent,
                status=AgentStatus.ERROR.value,
                message=exc.message,
            )
        )
    except Exception as exc:  # noqa: BLE001 - surfaced to the client as an error event
        logger.exception("Research run %s failed", run_id)
        await event_bus.publish(
            AgentEvent(
                run_id=run_id,
                agent="pipeline",
                status=AgentStatus.ERROR.value,
                message=str(exc),
            )
        )
    finally:
        await event_bus.close(run_id)
