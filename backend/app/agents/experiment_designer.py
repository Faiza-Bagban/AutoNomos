"""Experiment Designer agent: turns literature findings into a concrete experiment plan.

Placeholder implementation for the orchestrator skeleton — replaced with the
real Claude-driven design step in feature/agent-pipeline.
"""

from app.schemas.state import AgentName, AgentStatus, ResearchState


async def experiment_designer_node(state: ResearchState) -> dict:
    return {
        "current_agent": AgentName.EXPERIMENT_DESIGNER.value,
        "agent_statuses": {
            **state["agent_statuses"],
            AgentName.EXPERIMENT_DESIGNER.value: AgentStatus.COMPLETE.value,
        },
        "experiment_design": "",
    }
