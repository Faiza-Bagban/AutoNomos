"""Writer agent: compiles the final markdown/LaTeX research report.

Placeholder implementation for the orchestrator skeleton — replaced with the
real Claude-driven compilation step in feature/agent-pipeline.
"""

from app.schemas.state import AgentName, AgentStatus, ResearchState


async def writer_node(state: ResearchState) -> dict:
    return {
        "current_agent": AgentName.WRITER.value,
        "agent_statuses": {
            **state["agent_statuses"],
            AgentName.WRITER.value: AgentStatus.COMPLETE.value,
        },
        "final_report": "",
    }
