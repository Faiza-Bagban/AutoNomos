"""Lit Scout agent: searches arXiv + Semantic Scholar for relevant papers.

Placeholder implementation for the orchestrator skeleton — replaced with the
real arXiv/Semantic Scholar tool calls in feature/agent-lit-scout.
"""

from app.schemas.state import AgentName, AgentStatus, ResearchState


async def lit_scout_node(state: ResearchState) -> dict:
    return {
        "current_agent": AgentName.LIT_SCOUT.value,
        "agent_statuses": {
            **state["agent_statuses"],
            AgentName.LIT_SCOUT.value: AgentStatus.COMPLETE.value,
        },
        "papers": [],
    }
