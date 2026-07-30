"""Code Generator agent: writes runnable experiment code from the design doc.

Placeholder implementation for the orchestrator skeleton — replaced with the
real Claude-driven code generation step in feature/agent-pipeline.
"""

from app.schemas.state import AgentName, AgentStatus, ResearchState


async def code_generator_node(state: ResearchState) -> dict:
    return {
        "current_agent": AgentName.CODE_GENERATOR.value,
        "agent_statuses": {
            **state["agent_statuses"],
            AgentName.CODE_GENERATOR.value: AgentStatus.COMPLETE.value,
        },
        "generated_code": "",
    }
