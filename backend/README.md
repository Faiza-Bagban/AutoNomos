# AutoNomos Backend

FastAPI + LangGraph orchestrator for the 5-agent research pipeline (Lit Scout →
Experiment Designer → Code Generator → Critic → Writer).

All 5 agents are implemented:

- **Lit Scout** — arXiv + Semantic Scholar (`app/agents/lit_scout.py`)
- **Experiment Designer**, **Code Generator**, **Critic**, **Writer** — driven by a
  local LLM via [Ollama](https://ollama.com) (`app/agents/{experiment_designer,code_generator,critic,writer}.py`),
  sharing the retrying client in `app/core/llm.py`. No API key, no per-token cost,
  no rate limits — runs entirely on your own machine.

The Critic loop (`app/agents/graph.py`) sends the pipeline back to Code Generator with
the Critic's feedback until it's approved or `max_critic_iterations` is hit, then forwards
to Writer either way. Every LLM-calling node catches `LLMError` and raises
`AgentExecutionError`, which the runner turns into an `error` SSE event naming the specific
agent — the run's LangGraph checkpoint up to that point is preserved, so it isn't lost.

Lit Scout also persists every paper it finds into a local Chroma collection
(`app/core/vector_store.py`), keyed by URL, using Chroma's bundled local embedding
model (no API key/cost). This makes literature genuinely durable across runs instead
of being fetched and discarded — a real foundation for retrieval (e.g. reusing
previously-found papers on a related topic), though the pipeline doesn't yet query it
back into agent decision-making. Persistence is best-effort: a failure there is logged
and recorded in the run's errors, never fatal to the pipeline.

## Setup

```bash
cd backend
py -3.12 -m venv .venv          # 3.12 recommended — chromadb/langgraph wheels
.venv/Scripts/activate           # Windows; use `source .venv/bin/activate` on macOS/Linux
pip install -r requirements.txt
cp .env.example .env
```

Then install [Ollama](https://ollama.com/download), make sure it's running (the
installer starts it automatically; otherwise `ollama serve`), and pull the default
model:

```bash
ollama pull llama3.1:8b
```

Using a different model? Update `OLLAMA_MODEL` in `.env` to match.

## Run

```bash
uvicorn app.main:app --reload --port 8000
```

- `GET /api/health` — liveness + whether Ollama is actually reachable at `OLLAMA_BASE_URL`
- `POST /api/research` — body `{"topic": "...", "max_critic_iterations": 3}`, returns `{"run_id": "..."}` and starts the pipeline in the background
- `GET /api/research/{run_id}/events` — Server-Sent Events stream of `agent_update` events as each node completes, ending with a `done` event. Each event's `data` includes `agent_statuses` plus that node's actual output (`papers`, `experiment_design`, `generated_code`, `critic_feedback`/`critic_iteration`, or `final_report`) so a frontend can render real content as it arrives, not just status dots.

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
- **LLM**: [Ollama](https://ollama.com) runs entirely locally — no API key, no
  per-token billing, no rate limits. The only cost is your own machine's compute -
  and on CPU-only hardware, that cost is real: a full pipeline run (`llama3.1:8b`,
  no GPU, `max_critic_iterations=1`) was timed end-to-end at ~20 minutes (Lit Scout
  5s, Experiment Designer ~3min, Code Generator ~5.5min, Critic ~3.5min, Writer
  ~8min). Each additional critic iteration re-runs Code Generator + Critic, adding
  roughly another 9 minutes. A GPU (or a smaller/quantized model) will be
  substantially faster; budget accordingly for live demos.

## Deploy

**Local / self-hosted is the straightforward path.** Ollama needs to run
somewhere with enough RAM to hold the model (~5-8GB for an 8B model) — that's
your own machine, or a self-hosted server/VM you control. Point `OLLAMA_BASE_URL`
at wherever Ollama is actually running relative to the backend process.

**A typical PaaS free tier (Render/Railway) is a poor fit for Ollama specifically** -
their free containers usually offer far less RAM than an LLM needs and have no
GPU, so this isn't a drop-in "just deploy it" situation the way the arXiv/Chroma/
SQLite pieces are. Two ways to still get a publicly-deployed demo:

1. Deploy the backend to Render/Railway as usual for the API/orchestration, but
   point `OLLAMA_BASE_URL` at an Ollama instance you run elsewhere (a home
   machine, a small always-on VM, etc.) that's reachable from the deployed backend.
2. Swap `app/core/llm.py` for a free *hosted* LLM API (e.g. Groq's free tier, which
   serves open models like Llama fast with no card required) for the deployed
   environment, while keeping Ollama for local development. Both share the same
   `call_llm(...)` call sites in the 4 LLM-driven agents, so this is a contained
   change to `app/core/llm.py` and `app/core/config.py`.

If you deploy the backend without either of these, Lit Scout (arXiv/Semantic
Scholar/Chroma) will work fine, but the other 4 agents will fail with a clear
"could not reach Ollama" error - graceful, not a crash, but no real report will
be produced.

- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Set `OLLAMA_BASE_URL` (and optionally `SEMANTIC_SCHOLAR_API_KEY`,
  `CORS_ORIGINS` to your deployed frontend URL) as environment variables.
- `CHROMA_PERSIST_DIR` / `CHECKPOINT_DB_PATH` need a persistent disk to
  survive restarts; both free tiers offer a small persistent volume you can
  mount at `/data` (then point those two env vars there).
