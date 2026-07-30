# AutoNomos Backend

FastAPI + LangGraph orchestrator for the 5-agent research pipeline (Lit Scout →
Experiment Designer → Code Generator → Critic → Writer).

All 5 agents are implemented:

- **Lit Scout** — arXiv + Semantic Scholar + CrossRef (`app/agents/lit_scout.py`), queried
  concurrently. CrossRef indexes DOI metadata across nearly all publishers, including
  IEEE and ACM journals/conferences - broadening literature coverage without needing
  IEEE Xplore's registered API key or scraping ACM's paywalled site (neither of which
  has a legitimate free, unauthenticated option). Every returned paper is numbered
  ([1], [2], ...) so the Writer can cite it consistently rather than inventing its own
  numbering.
- **Experiment Designer**, **Code Generator**, **Critic**, **Writer** — driven by a
  local LLM via [Ollama](https://ollama.com) (`app/agents/{experiment_designer,code_generator,critic,writer}.py`),
  sharing the retrying client in `app/core/llm.py`. No API key, no per-token cost,
  no rate limits — runs entirely on your own machine. The Writer produces proper
  citations: bracketed in-text references like `[3]` matching Lit Scout's numbered
  list, plus a `## References` section with full author/title/venue/URL per entry.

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
ollama pull llama3.2:3b
```

Using a different model? Update `OLLAMA_MODEL` in `.env` to match. `llama3.2:3b` is
the speed-tuned default for CPU-only hardware - see the timing note below before
switching to something bigger.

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

- **arXiv API**: free, unauthenticated, no rate-limit key required (though it does
  rate-limit under heavy automated use - handled the same way as Semantic Scholar's
  429s: caught, logged, degrades gracefully to whatever other sources succeeded).
- **Semantic Scholar API**: free without a key at a lower rate limit; set
  `SEMANTIC_SCHOLAR_API_KEY` to raise it (still free — request one at
  semanticscholar.org/product/api).
- **CrossRef API**: free, unauthenticated, no signup, no rate-limit key - identifies
  itself with a descriptive User-Agent (CrossRef's "polite pool" convention) rather
  than an API key. Covers IEEE/ACM/Springer/Elsevier/etc. DOI metadata; abstracts are
  present for some records and absent for others (that metadata field is optional and
  not every publisher submits it) - Lit Scout handles either case.
- **Chroma**: runs embedded/local (`CHROMA_PERSIST_DIR`), no hosted DB cost.
- **LangGraph checkpoints**: local SQLite file (`CHECKPOINT_DB_PATH`), makes
  runs resumable across restarts with no external dependency.
- **Event bus** (`app/core/events.py`) is an in-process `asyncio.Queue` per
  run — correct for a single free-tier instance (Render/Railway). Scaling to
  multiple instances would need a shared broker (e.g. Redis pub/sub).
- **LLM**: [Ollama](https://ollama.com) runs entirely locally — no API key, no
  per-token billing, no rate limits. The only cost is your own machine's compute -
  and on CPU-only hardware, that cost is real. Two full pipeline runs were timed
  end-to-end (no GPU, `max_critic_iterations=1`):
  - `llama3.1:8b`: ~20 min total (Lit Scout 5s, Experiment Designer ~3min, Code
    Generator ~5.5min, Critic ~3.5min, Writer ~8min).
  - `llama3.2:3b` (the default): ~16 min total on a *harder*, more heavily-cited
    prompt (Lit Scout 5-90s depending on whether arXiv/S2 are rate-limiting that
    run, Experiment Designer ~2min, Code Generator ~2min, Critic ~1.4min, Writer
    ~9min). The earlier pipeline stages are genuinely ~2-3x faster with the smaller
    model; Writer didn't speed up proportionally because generating proper
    citations (in-text `[n]` + a full References section) is real additional work
    that partly offsets the per-token speedup. Net effect: meaningfully faster, not
    a flat 3x - honest expectations matter more here than a clean number.
  - Each additional critic iteration re-runs Code Generator + Critic, adding
    roughly another 3-9 minutes depending on model. A GPU (this was tested on
    integrated graphics only - Ollama ran 100% CPU) will be substantially faster;
    budget accordingly for live demos.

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
