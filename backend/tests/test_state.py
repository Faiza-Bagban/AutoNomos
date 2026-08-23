from app.schemas.state import AgentName, AgentStatus, initial_state


def test_initial_state_defaults():
    state = initial_state("run-1", "quantum error correction", max_critic_iterations=2)

    assert state["run_id"] == "run-1"
    assert state["topic"] == "quantum error correction"
    assert state["papers"] == []
    assert state["critic_iteration"] == 0
    assert state["max_critic_iterations"] == 2
    assert state["errors"] == []
    assert set(state["agent_statuses"]) == {name.value for name in AgentName}
    assert all(status == AgentStatus.PENDING.value for status in state["agent_statuses"].values())
