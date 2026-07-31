"""Builds the LangGraph StateGraph wiring the research pipeline together.

Pipeline shape:

    lit_scout -> literature_reviewer -> experiment_designer -> code_generator -> critic --+
                                                                     ^                     |
                                                                     |  (not approved &    |
                                                                     |   iterations left)  |
                                                                     +---------------------+
                                                                                            | (approved or
                                                                                            |  out of iterations)
                                                                                            v
                                                                                         writer -> END

The sqlite checkpointer persists state after every node so a run can be
resumed (or its history inspected) by `run_id` (used as the LangGraph
`thread_id`) even after a server restart.
"""

from contextlib import asynccontextmanager

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, StateGraph

from app.agents.code_generator import code_generator_node
from app.agents.critic import critic_node
from app.agents.experiment_designer import experiment_designer_node
from app.agents.lit_scout import lit_scout_node
from app.agents.literature_reviewer import literature_reviewer_node
from app.agents.writer import writer_node
from app.schemas.state import AgentName, ResearchState


def _route_after_critic(state: ResearchState) -> str:
    feedback = state["critic_feedback"]
    if not feedback:
        return AgentName.CODE_GENERATOR.value

    approved = feedback[-1]["approved"]
    exhausted = state["critic_iteration"] >= state["max_critic_iterations"]
    if approved or exhausted:
        return AgentName.WRITER.value
    return AgentName.CODE_GENERATOR.value


def build_graph() -> StateGraph:
    graph = StateGraph(ResearchState)

    graph.add_node(AgentName.LIT_SCOUT.value, lit_scout_node)
    graph.add_node(AgentName.LITERATURE_REVIEWER.value, literature_reviewer_node)
    graph.add_node(AgentName.EXPERIMENT_DESIGNER.value, experiment_designer_node)
    graph.add_node(AgentName.CODE_GENERATOR.value, code_generator_node)
    graph.add_node(AgentName.CRITIC.value, critic_node)
    graph.add_node(AgentName.WRITER.value, writer_node)

    graph.set_entry_point(AgentName.LIT_SCOUT.value)
    graph.add_edge(AgentName.LIT_SCOUT.value, AgentName.LITERATURE_REVIEWER.value)
    graph.add_edge(AgentName.LITERATURE_REVIEWER.value, AgentName.EXPERIMENT_DESIGNER.value)
    graph.add_edge(AgentName.EXPERIMENT_DESIGNER.value, AgentName.CODE_GENERATOR.value)
    graph.add_edge(AgentName.CODE_GENERATOR.value, AgentName.CRITIC.value)
    graph.add_conditional_edges(
        AgentName.CRITIC.value,
        _route_after_critic,
        {
            AgentName.CODE_GENERATOR.value: AgentName.CODE_GENERATOR.value,
            AgentName.WRITER.value: AgentName.WRITER.value,
        },
    )
    graph.add_edge(AgentName.WRITER.value, END)

    return graph


@asynccontextmanager
async def compiled_graph(checkpoint_db_path: str):
    """Yields a compiled, checkpointed graph. Caller owns the sqlite connection lifetime."""

    async with AsyncSqliteSaver.from_conn_string(checkpoint_db_path) as checkpointer:
        yield build_graph().compile(checkpointer=checkpointer)
