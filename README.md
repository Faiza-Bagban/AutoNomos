# AutoNomos

A multi-agent research copilot. Give it a topic; five specialized agents —
**Lit Scout**, **Experiment Designer**, **Code Generator**, **Critic**, and **Writer** —
collaborate in real time to search the literature (arXiv, Semantic Scholar, and
CrossRef — covering IEEE/ACM-published work too), design an experiment, write code,
self-review it, and compile a final report with proper numbered citations, streamed
live to the browser as it happens.

> **Demo:** _screenshot/GIF placeholder — record a run of `/research` and drop it here._
> `docs/demo.gif`

## Architecture

```mermaid
graph TD
    subgraph Frontend["Next.js Frontend (Vercel)"]
        Landing["Landing page — 3D hero, agent showcase"]
        Research["/research — pipeline visualizer"]
    end

    subgraph Backend["FastAPI Backend (Render / Railway)"]
        API["REST API<br/>POST /api/research"]
        SSE["SSE stream<br/>GET /api/research/:id/events"]
        Orchestrator["LangGraph orchestrator"]
        LitScout["Lit Scout"]
        ExpDesigner["Experiment Designer"]
        CodeGen["Code Generator"]
        Critic["Critic"]
        Writer["Writer"]
    end

    Ollama[("Ollama — local LLM")]
    ArXiv[("arXiv API")]
    S2[("Semantic Scholar API")]
    CrossRef[("CrossRef API<br/>DOI metadata incl. IEEE/ACM")]
    Chroma[("Chroma — local vector store")]
    SQLite[("SQLite — LangGraph checkpoints")]

    Research -->|"topic"| API --> Orchestrator
    Research <-->|"live agent_update events"| SSE
    Orchestrator --> SSE

    Orchestrator --> LitScout --> ExpDesigner --> CodeGen --> Critic
    Critic -->|"changes requested,<br/>iterations remain"| CodeGen
    Critic -->|"approved or<br/>iterations exhausted"| Writer

    LitScout --> ArXiv
    LitScout --> S2
    LitScout --> CrossRef
    LitScout --> Chroma
    ExpDesigner --> Ollama
    CodeGen --> Ollama
    Critic --> Ollama
    Writer -->|"in-text [n] citations +<br/>References section"| Ollama
    Orchestrator --> SQLite
```

Every node writes a checkpoint to SQLite before moving on, so a run can be resumed by
`run_id` even after a backend restart. Reconnecting to `/events` mid-run (a dropped
tab, a flaky network, a host's idle-timeout) picks the live stream back up instead of
losing the run.

## Repo layout

```
AutoNomos/
├── backend/               FastAPI + LangGraph orchestrator (Python)
│   ├── app/agents/        the 5 agents, the graph, the runner
│   ├── app/api/           HTTP + SSE routes
│   ├── app/core/          config, Ollama client, event bus, vector store
│   └── tests/             pytest suite
└── next-monorepo/
    └── apps/web/          Next.js frontend
        ├── app/           landing page ("/") and pipeline UI ("/research")
        ├── components/    landing sections + pipeline visualizer
        └── hooks/         useResearchRun (SSE lifecycle)
```

## Setup

### Backend

```bash
cd backend
py -3.12 -m venv .venv          # 3.12 recommended — best current wheel support
                                 # for chromadb/langgraph among installed versions
.venv/Scripts/activate           # Windows; `source .venv/bin/activate` on macOS/Linux
pip install -r requirements.txt
cp .env.example .env
ollama pull llama3.2:3b          # needs https://ollama.com/download installed + running
uvicorn app.main:app --reload --port 8000
```

See [`backend/README.md`](backend/README.md) for the full API reference, free-tier
notes, and deploy instructions.

### Frontend

```bash
cd next-monorepo/apps/web
npm install
cp .env.local.example .env.local   # NEXT_PUBLIC_API_URL, default http://localhost:8000
npm run dev
```

Visit `http://localhost:3000` for the landing page, `http://localhost:3000/research`
to run the pipeline (needs the backend running).

### Test

```bash
cd backend && pytest
```

58 tests cover agent logic (success/failure/degradation paths for every node, all
three literature sources), the critic loop's routing, the SSE event payload and
reconnect behavior, and the vector store. The frontend doesn't have an automated
test suite (out of scope for this project) — verify UI changes by running both
servers and exercising `/research`.

## Zero-cost constraints

Every external dependency here has a free tier and the code is written to degrade
gracefully rather than fail when a free tier is hit:

- **arXiv API** — free, unauthenticated, no key.
- **Semantic Scholar API** — free without a key at a lower rate limit (this project
  hit that limit repeatedly during development; Lit Scout's 429 retry/backoff and
  graceful degradation to arXiv-only results were exercised for real, not just in
  theory). Set `SEMANTIC_SCHOLAR_API_KEY` to raise it — still free.
- **CrossRef API** — free, unauthenticated, no signup, indexes DOI metadata across
  nearly all publishers (including IEEE and ACM). This is the answer to "search IEEE
  Xplore and ACM": IEEE's own API needs a personally-registered free key, and ACM has
  no public API at all (scraping it would violate their terms of service) — CrossRef
  legitimately covers similar ground with zero setup. Verified live: a query on
  "software defined networking" returned real IEEE conference papers (IFIP Networking,
  IEEE Cloud Computing, etc.) with correct DOIs, after arXiv and Semantic Scholar both
  happened to be rate-limited in that same run — the pipeline still completed using
  CrossRef's results alone.
- **Chroma** — runs embedded/local with its own bundled embedding model; no hosted
  vector DB, no API key.
- **LangGraph checkpoints** — local SQLite file; no external dependency.
- **LLM** — [Ollama](https://ollama.com), running entirely on your own machine. No
  API key, no per-token billing, no rate limits, ever. See
  [`backend/README.md`](backend/README.md#deploy) for the tradeoff this creates when
  deploying the backend to a typical free-tier host (they generally don't have the
  RAM to run an LLM locally) and two ways around it.
- **Deployment** — Vercel (frontend) and Render/Railway (backend) free tiers.

## Known limitations

- **Vector store isn't retrieval-augmented yet.** Lit Scout persists every paper it
  finds into Chroma (`backend/app/core/vector_store.py`), but no agent queries it back
  — it's a real, working persistence layer, not yet used for cross-run retrieval or
  dedup. A natural next step.
- **SSE event bus is single-process** (`backend/app/core/events.py`, an in-memory
  `asyncio.Queue` per run). Correct for one free-tier backend instance; scaling to
  multiple instances needs a shared broker (e.g. Redis pub/sub).
- **`npm audit` flags dependencies bundled inside Next.js itself** (`sharp`, `postcss`)
  that aren't independently upgradable without forcing an override — deliberately not
  forced, since these are build/image-processing libraries whose CVEs concern
  untrusted input this app doesn't process (we don't run user-supplied images or CSS
  through them). `eslint`'s own `brace-expansion` advisory is a dev-time-only
  dependency, not shipped to production. Documented here rather than silently ignored;
  worth revisiting each time Next.js ships a patch release.
- **No automated frontend tests.** UI correctness here was verified by hand (typecheck,
  lint, production build, and live browser runs via Playwright against the real
  backend) rather than an automated suite.

## Roadmap (build order)

This project was built incrementally, one feature branch at a time, each with its own
working demo before moving on:

1. `feature/backend-orchestrator` — FastAPI skeleton, LangGraph state schema, checkpointing, SSE
2. `feature/agent-lit-scout` — real arXiv + Semantic Scholar integration
3. `feature/agent-pipeline` — the remaining 4 agents, the critic loop, the shared LLM client
4. `feature/frontend-landing` — animated landing page, 3D hero background
5. `feature/pipeline-visualizer` — the live `/research` UI, wired to the backend's SSE stream
6. `feature/integration` — end-to-end verification; found and fixed an SSE-reconnect bug
7. `fix/polish` — dependency/security review, animation polish, real Chroma wiring, this README
8. `feature/local-llm-ollama` — swapped Claude for local Ollama inference (no LLM cost, ever)
9. `feature/faster-model-citations-crossref` — faster default model, proper numbered
   citations in the final report, CrossRef as a third literature source (covering
   IEEE/ACM-published work without needing a registered key or scraping)
