"""Critic agent: reviews the generated code/design and decides whether to loop back.

Placeholder implementation for the orchestrator skeleton — replaced with the
real Claude-driven review step in feature/agent-pipeline. The routing logic
in app/agents/graph.py already implements the real self-review loop: it reads
`critic_feedback[-1]["approved"]` and `critic_iteration` vs
`max_critic_iterations` to decide whether to send the pipeline back to the
Code Generator or forward to the Writer.
"""

from app.schemas.state import AgentName, AgentStatus, ResearchState


async def critic_node(state: ResearchState) -> dict:
    iteration = state["critic_iteration"] + 1
    approved = iteration >= state["max_critic_iterations"]

    return {
        "current_agent": AgentName.CRITIC.value,
        "agent_statuses": {
            **state["agent_statuses"],
            AgentName.CRITIC.value: AgentStatus.COMPLETE.value,
        },
        "critic_iteration": iteration,
        "critic_feedback": [
            {
                "iteration": iteration,
                "approved": approved,
                "comments": "",
            }
        ],
    }
