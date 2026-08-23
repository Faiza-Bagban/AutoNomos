"use client"

import { motion } from "framer-motion"
import { AlertCircle } from "lucide-react"

import { ExportButton } from "@/components/pipeline/export-button"
import { FinalReport } from "@/components/pipeline/final-report"
import { LiteratureReview } from "@/components/pipeline/literature-review"
import { LiveLog } from "@/components/pipeline/live-log"
import { PipelineVisualizer } from "@/components/pipeline/pipeline-visualizer"
import { ResearchForm } from "@/components/pipeline/research-form"
import { useResearchRun } from "@/hooks/use-research-run"
import { researchExportUrl } from "@/lib/api"

export default function ResearchPage() {
  const { state, start } = useResearchRun()
  const isRunning = state.phase === "starting" || state.phase === "running"

  return (
    <main className="mx-auto max-w-4xl px-6 py-16">
      <div className="mb-10 text-center">
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">
          Start a research run
        </h1>
        <p className="mx-auto mt-3 max-w-xl text-balance text-muted-foreground">
          Give the pipeline a topic and watch Lit Scout, Literature Reviewer, Experiment
          Designer, Code Generator, Critic, and Writer collaborate in real time.
        </p>
        <p className="mx-auto mt-2 max-w-xl text-balance text-xs text-muted-foreground/70">
          The 4 LLM-driven agents run on a local model via Ollama (no per-token cost, but
          noticeably slower than a hosted API on CPU-only hardware) — expect roughly 15-20
          minutes end-to-end, with Writer taking longest since it also compiles proper
          numbered citations. Fewer critic iterations means a faster run.
        </p>
      </div>

      <ResearchForm disabled={isRunning} onSubmit={start} />

      {state.phase !== "idle" && (
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="mt-10 flex flex-col gap-6"
        >
          <PipelineVisualizer
            agentStatuses={state.agentStatuses}
            criticIteration={state.criticIteration}
          />

          {state.phase === "error" && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive"
            >
              <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
              <div>
                <p className="font-medium">
                  {state.errorAgent ? `${state.errorAgent} failed` : "Something went wrong"}
                </p>
                <p className="text-destructive/80">{state.errorMessage}</p>
              </div>
            </div>
          )}

          <LiveLog entries={state.log} />

          {state.papers.length > 0 && (
            <section aria-labelledby="papers-heading">
              <h2 id="papers-heading" className="mb-3 text-lg font-medium">
                Literature found ({state.papers.length})
              </h2>
              <ul className="grid gap-3 sm:grid-cols-2">
                {state.papers.map((paper, index) => (
                  <motion.li
                    key={paper.url || paper.title}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.3, delay: Math.min(index * 0.04, 0.4) }}
                    className="rounded-lg border border-border/60 bg-card/40 p-4 text-sm"
                  >
                    <a
                      href={paper.url}
                      target="_blank"
                      rel="noreferrer"
                      className="font-medium text-foreground hover:text-indigo-400"
                    >
                      {paper.title}
                    </a>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {paper.venue || paper.source} · {paper.published}
                    </p>
                  </motion.li>
                ))}
              </ul>
            </section>
          )}

          <LiteratureReview review={state.literatureReview} gaps={state.researchGaps} />

          {state.runId && state.literatureReview && (
            <div className="flex justify-end">
              <ExportButton exportUrl={researchExportUrl(state.runId)} />
            </div>
          )}

          <FinalReport report={state.finalReport} />
        </motion.div>
      )}
    </main>
  )
}
