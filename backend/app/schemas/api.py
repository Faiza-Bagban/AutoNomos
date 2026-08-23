"""Pydantic models for the public HTTP/SSE API (distinct from the internal LangGraph state)."""

from pydantic import BaseModel, Field


class ResearchRequest(BaseModel):
    topic: str = Field(min_length=3, max_length=500)
    max_critic_iterations: int = Field(default=3, ge=1, le=10)
    # If True, Lit Scout drops any paper not tagged high_impact (top quartile by
    # citation count within this run's own results - see Paper.high_impact).
    high_impact_only: bool = False
    # Free-text target journal/venue, e.g. "IEEE Transactions on Networking" or
    # "Neurocomputing". Used only at LaTeX export time (GET /api/research/{id}/export)
    # to pick a template - see app/core/latex_templates.py. Optional; an empty/
    # unrecognized value falls back to a generic unstyled template.
    target_journal: str = ""


class ResearchRunCreated(BaseModel):
    run_id: str
    status: str = "started"


class AgentEvent(BaseModel):
    """One SSE message describing a pipeline state transition."""

    run_id: str
    agent: str
    status: str
    message: str = ""
    data: dict = Field(default_factory=dict)


class HealthResponse(BaseModel):
    status: str = "ok"
    llm_reachable: bool
