# AutoNomos Backend

FastAPI + LangGraph orchestrator for the 5-agent research pipeline (Lit Scout →
Experiment Designer → Code Generator → Critic → Writer).

> Agent implementations are currently placeholder stubs — the orchestrator,
> state schema, checkpointing, and streaming API are complete and tested.
> Real agent logic lands in `feature/agent-lit-scout` and `feature/agent-pipeline`.

## Setup

```bash
cd backend
py -3.12 -m venv .venv          # 3.12 recommended — chromadb/langgraph wheels
.venv/Scripts/activate           # Windows; use `source .venv/bin/activate` on macOS/Linux
pip install -r requirements.txt
cp .env.example .env             # then fill in ANTHROPIC_API_KEY
```

## Run

```bash
uvicorn app.main:app --reload --port 8000
```

- `GET /api/health` — liveness + whether `ANTHROPIC_API_KEY` is configured
- `POST /api/research` — body `{"topic": "...", "max_critic_iterations": 3}`, returns `{"run_id": "..."}` and starts the pipeline in the background
- `GET /api/research/{run_id}/events` — Server-Sent Events stream of `agent_update` events as each node completes, ending with a `done` event

## Test

```bash
pytest
```

## Free-tier notes

- **arXiv API**: free, unauthenticated, no rate-limit key required.
- **Semantic Scholar API**: free without a key at a lower rate limit; set
  `SEMANTIC_SCHOLAR_API_KEY` to raise it (still free — request one at
  semanticscholar.org/product/api).
- **Chroma**: runs embedded/local (`CHROMA_PERSIST_DIR`), no hosted DB cost.
- **LangGraph checkpoints**: local SQLite file (`CHECKPOINT_DB_PATH`), makes
  runs resumable across restarts with no external dependency.
- **Event bus** (`app/core/events.py`) is an in-process `asyncio.Queue` per
  run — correct for a single free-tier instance (Render/Railway). Scaling to
  multiple instances would need a shared broker (e.g. Redis pub/sub).
- **Claude API**: uses whatever `ANTHROPIC_API_KEY` credit/tier you have; no
  other paid API is required anywhere in this backend.

## Deploy (Render / Railway free tier)

- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Set `ANTHROPIC_API_KEY` (and optionally `SEMANTIC_SCHOLAR_API_KEY`,
  `CORS_ORIGINS` to your deployed frontend URL) as environment variables.
- `CHROMA_PERSIST_DIR` / `CHECKPOINT_DB_PATH` need a persistent disk to
  survive restarts; both free tiers offer a small persistent volume you can
  mount at `/data` (then point those two env vars there).
