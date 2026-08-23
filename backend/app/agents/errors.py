class AgentExecutionError(Exception):
    """Raised by an agent node when it cannot produce a usable result.

    Caught by app/agents/runner.py, which emits a pipeline-level error SSE
    event and stops the run - the LangGraph sqlite checkpoint already saved
    after every prior successful node means the run can be retried/resumed
    by thread_id once the underlying issue (bad API key, outage, etc.) is
    fixed, instead of losing all prior progress.
    """

    def __init__(self, agent: str, message: str):
        self.agent = agent
        self.message = message
        super().__init__(f"{agent}: {message}")
