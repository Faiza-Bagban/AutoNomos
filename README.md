# AutoNomos

A multi-agent research copilot. Give it a topic; six specialized agents —
**Lit Scout**, **Literature Reviewer**, **Experiment Designer**, **Code Generator**,
**Critic**, and **Writer** — collaborate in real time to search the literature (arXiv,
Semantic Scholar, CrossRef, and OpenAlex — covering IEEE/ACM-published work too, plus
optional IEEE Xplore), check open-access full-text availability, synthesize a themed
literature review with a distinct research-gaps analysis, design an experiment that
targets one of those gaps, write code, self-review it, and compile a final report with
proper numbered citations, streamed live to the browser as it happens.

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
        Export["LaTeX export<br/>GET /api/research/:id/export"]
        Orchestrator["LangGraph orchestrator"]
        LitScout["Lit Scout"]
        LitReviewer["Literature Reviewer"]
        ExpDesigner["Experiment Designer"]
        CodeGen["Code Generator"]
        Critic["Critic"]
        Writer["Writer"]
    end

    Ollama[("Ollama — local LLM")]
    ArXiv[("arXiv API")]
    S2[("Semantic Scholar API")]
    CrossRef[("CrossRef API<br/>DOI metadata incl. IEEE/ACM")]
    OpenAlex[("OpenAlex API<br/>citations, OA status, concepts")]
    Unpaywall[("Unpaywall API<br/>full-text availability")]
    Chroma[("Chroma — local vector store")]
    SQLite[("SQLite — LangGraph checkpoints")]

    Research -->|"topic + target_journal"| API --> Orchestrator
    Research <-->|"live agent_update events"| SSE
    Orchestrator --> SSE
    Research -->|"Download LaTeX Package"| Export
    Export -->|"reads checkpointed state"| SQLite

    Orchestrator --> LitScout --> LitReviewer --> ExpDesigner --> CodeGen --> Critic
    Critic -->|"changes requested,<br/>iterations remain"| CodeGen
    Critic -->|"approved or<br/>iterations exhausted"| Writer

    LitScout --> ArXiv
    LitScout --> S2
    LitScout --> CrossRef
    LitScout --> OpenAlex
    LitScout -->|"per-paper enrichment,<br/>opt-in"| Unpaywall
    LitScout --> Chroma
    LitReviewer -->|"synthesis + gap analysis,<br/>feeds ExpDesigner"| Ollama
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
│   ├── app/agents/        the 6 agents, the graph, the runner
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

129 tests (1 skipped unless a local LaTeX toolchain is present) cover agent logic
(success/failure/degradation paths for every node, all six literature sources
including cross-source DOI dedup, full-text enrichment, and the high-impact/ACM
tagging, the Literature Reviewer's parsing/fallback behavior), the critic loop's
routing, the SSE event payload and reconnect behavior, the vector store, LaTeX
template selection/generation, and the export `.zip`'s structure and content. The
frontend doesn't have an automated test suite (out of scope for this project) —
verify UI changes by running both servers and exercising `/research`.

## Zero-cost constraints

Every external dependency here has a free tier and the code is written to degrade
gracefully rather than fail when a free tier is hit:

- **arXiv API** — free, unauthenticated, no key.
- **Semantic Scholar API** — free without a key at a lower rate limit (this project
  hit that limit repeatedly during development; Lit Scout's 429 retry/backoff and
  graceful degradation to arXiv-only results were exercised for real, not just in
  theory). Set `SEMANTIC_SCHOLAR_API_KEY` to raise it — still free.
- **CrossRef + OpenAlex APIs** — free, unauthenticated, no signup, both index DOI
  metadata across nearly all publishers (including IEEE and ACM). This is the answer
  to "search IEEE Xplore and ACM": IEEE's own API needs a personally-registered free
  key, and ACM has no public API at all (scraping it would violate their terms of
  service) — CrossRef/OpenAlex legitimately cover similar ground with zero setup.
  Verified live repeatedly: real IEEE conference papers (IFIP Networking, IEEE Cloud
  Computing, etc.) and real ACM-published papers (correctly tagged when no free full
  text exists, correctly *not* tagged when they're genuinely open access) turned up
  with correct DOIs across multiple test runs, including one where arXiv and Semantic
  Scholar both happened to be rate-limited simultaneously and the pipeline still
  completed using CrossRef/OpenAlex results alone.
- **Unpaywall API** — free, opt-in (`UNPAYWALL_EMAIL`), finds legal open-access
  full-text copies by DOI. Genuinely requires a real email, unlike every other free
  API here (confirmed live: rejects `@example.com` with a 422).
- **IEEE Xplore API** — optional, off unless you register your own free key. Not
  live-verified (no key was available in this environment) — implemented defensively
  against IEEE's public docs; see `backend/README.md` for details.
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

- **`high_impact` is not a Scimago SJR journal quartile.** The original plan was to
  filter by Scimago's journal-quartile ranking; their CSV export turned out to be
  behind a genuine Cloudflare JS challenge (verified live, even with browser headers)
  with no legitimate automated access. `high_impact` is a locally-computed substitute
  instead — top quartile by citation count *within each run's own results*, not a
  journal's long-term prestige ranking. See `backend/README.md#why-not-real-scimago-q1-filtering`
  for the full rationale.
- **IEEE Xplore's client is unverified.** No registered key was available in this
  environment to test it against a real response; it's implemented defensively
  against IEEE's public API docs and off by default.
- **Literature Reviewer's gap analysis is honestly mediocre on small models, and only
  somewhat better on bigger ones.** A live side-by-side comparison (same real papers)
  found `llama3.2:3b`'s gap analysis leaned toward restating individual papers' own
  stated limitations rather than genuine cross-paper synthesis; `llama3.1:8b` (2.4x
  slower) was *somewhat* more synthesized but not dramatically better. This is a
  genuinely harder reasoning task than the pipeline's other steps - see
  `backend/README.md` for the full comparison. Don't expect either model size to
  produce publication-quality gap analysis without further prompt work.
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
- **No automated frontend tests.** UI correctness here was verified by hand: typecheck,
  lint, and production build all pass, and the exact request/response shapes the UI
  depends on (SSE event field names, CORS headers on both the frontend's origin and
  the new export endpoint, the literature-reviewer stage's payload) were verified
  live against the real running backend. No Playwright/browser-automation tool was
  available in the session that built the Slice 5 frontend work specifically, so
  that slice's actual rendered-DOM behavior (as opposed to the data it consumes)
  wasn't screenshot-verified - a narrower form of "verified by hand" than earlier
  slices, worth a manual click-through before relying on it for a demo.
- **LaTeX export doesn't write your paper for you.** Only Introduction, Literature
  Review, and References are auto-populated; Abstract, Methodology, Results &
  Discussion, and Conclusion are left as `% TODO:` placeholders on purpose - this
  is a structured drafting aid, not a paper generator. `GET /api/research/{run_id}/export`
  (Slice 4) returns a real, self-contained `.zip` (bundled template `.cls`/`.bst`
  files, split section `.tex` files, `refs.bib`, a generated `README.txt`), with a
  "Download LaTeX Package (.zip)" button on `/research` (Slice 5) that appears as
  soon as the Literature Reviewer stage completes - no need to wait for the full
  pipeline. "Compiles cleanly on Overleaf" is approached via structural checks
  (every `\input` path present,
  every `\cite{}` resolvable in `refs.bib`) plus an opt-in `pdflatex` smoke test
  that's skipped, not faked, in this project's toolchain-less dev environment.
  Two sourcing caveats on the bundled templates, both documented in
  `backend/app/resources/latex_templates/PROVENANCE.md`: the originally-planned
  "svjour3" template doesn't exist on CTAN under that name (its real equivalent has
  undocumented licensing), so Springer's own official `llncs` package is used
  instead; and `elsarticle.cls` was manually extracted from its docstrip source
  (no local LaTeX toolchain to run the official extraction), so - unlike the other
  two templates, used unmodified as downloaded - it wasn't compile-tested
  end-to-end.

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
10. `feat/lit-review-journal-export` (Slice 1) — OpenAlex + optional IEEE Xplore as
    two more literature sources, Unpaywall full-text enrichment, DOI-based cross-
    source dedup, ACM full-text tagging, and a locally-computed `high_impact` signal
    (see "Known limitations" for why this isn't Scimago SJR quartile filtering)
11. `feat/lit-review-journal-export` (Slice 2) — new Literature Reviewer agent
    (Lit Scout → **Literature Reviewer** → Experiment Designer): structured per-paper
    notes, a thematically-grouped literature review, a distinct cross-paper gap
    analysis that feeds forward into Experiment Designer's prompt, best-effort
    full-text PDF extraction (`pypdf`) for papers Unpaywall found, and per-agent
    model overrides so this one step can use a bigger model than the rest of the
    pipeline without changing everything else
12. `feat/lit-review-journal-export` (Slice 3) — journal-ready LaTeX generation: an
    optional `target_journal` field picks one of three real, bundled CTAN templates
    (IEEE `IEEEtran`, Springer `llncs`, Elsevier `elsarticle`, sourced and licensed
    per `backend/app/resources/latex_templates/PROVENANCE.md`) or falls back to a
    generic template; Introduction/Literature Review/References are populated from
    the Literature Reviewer's real output with `[n]` citations converted to
    `\cite{refn}`, while Abstract/Methodology/Results/Conclusion stay `% TODO:`
    placeholders by design (see "Known limitations"). Backend-only for now — the
    download endpoint and frontend UI are future slices.
13. `feat/lit-review-journal-export` (Slice 4) — `GET /api/research/{run_id}/export`:
    a self-contained `.zip` (split `sections/*.tex` files pulled into `main.tex`
    via `\input`, `refs.bib`, the selected template's own `.cls`/`.bst` files, a
    generated `README.txt` noting what's filled in vs TODO plus any per-run
    caveats) built straight from the run's LangGraph checkpoint - works even
    mid-pipeline or after a backend restart. Live-verified: started a real run,
    waited for the Literature Reviewer via SSE, then downloaded a real, correctly
    structured zip. Frontend UI (download button) is still Slice 5.
14. `feat/lit-review-journal-export` (Slice 5) — frontend: a `target_journal`
    input on the `/research` form, an inline Literature Review + Research Gaps
    preview (reusing the existing markdown-rendering pattern), and a "Download
    LaTeX Package (.zip)" button that appears as soon as the Literature Reviewer
    stage completes. Also closed a real pre-existing gap found while wiring this
    up: the pipeline visualizer and SSE consumer never accounted for the
    Literature Reviewer node added in Slice 2 at all - fixed alongside this
    slice's own work. No new dependencies; typecheck/lint/build all pass, and the
    exact data the UI depends on (SSE payload shape, CORS on both the events and
    export endpoints) was verified live against the real backend - see "Known
    limitations" for what wasn't (rendered-DOM/browser verification).
