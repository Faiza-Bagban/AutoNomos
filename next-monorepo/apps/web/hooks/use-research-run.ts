"use client"

import * as React from "react"

import { ApiError, researchEventsUrl, startResearch } from "@/lib/api"
import type {
  AgentEvent,
  AgentStatus,
  CriticFeedback,
  Paper,
  PipelineAgent,
} from "@/lib/pipeline-types"
import { AGENT_ORDER } from "@/lib/pipeline-types"

export type RunPhase = "idle" | "starting" | "running" | "done" | "error"

export interface LogEntry {
  id: string
  agent: string
  status: AgentStatus
  message: string
  timestamp: number
}

export interface ResearchRunState {
  phase: RunPhase
  runId: string | null
  agentStatuses: Record<PipelineAgent, AgentStatus>
  papers: Paper[]
  literatureReview: string
  researchGaps: string
  experimentDesign: string
  generatedCode: string
  criticFeedback: CriticFeedback[]
  criticIteration: number
  finalReport: string
  errorAgent: string | null
  errorMessage: string | null
  log: LogEntry[]
}

function initialAgentStatuses(): Record<PipelineAgent, AgentStatus> {
  return Object.fromEntries(AGENT_ORDER.map((agent) => [agent, "pending"])) as Record<
    PipelineAgent,
    AgentStatus
  >
}

function initialState(): ResearchRunState {
  return {
    phase: "idle",
    runId: null,
    agentStatuses: initialAgentStatuses(),
    papers: [],
    literatureReview: "",
    researchGaps: "",
    experimentDesign: "",
    generatedCode: "",
    criticFeedback: [],
    criticIteration: 0,
    finalReport: "",
    errorAgent: null,
    errorMessage: null,
    log: [],
  }
}

let logIdCounter = 0

export function useResearchRun() {
  const [state, setState] = React.useState<ResearchRunState>(initialState)
  const eventSourceRef = React.useRef<EventSource | null>(null)

  const closeStream = React.useCallback(() => {
    eventSourceRef.current?.close()
    eventSourceRef.current = null
  }, [])

  React.useEffect(() => closeStream, [closeStream])

  const start = React.useCallback(
    async (topic: string, maxCriticIterations: number, targetJournal: string = "") => {
      closeStream()
      setState({ ...initialState(), phase: "starting" })

      let runId: string
      try {
        const response = await startResearch(topic, maxCriticIterations, targetJournal)
        runId = response.run_id
      } catch (error) {
        const message = error instanceof ApiError ? error.message : "Failed to start research run"
        setState((prev) => ({ ...prev, phase: "error", errorMessage: message }))
        return
      }

      setState((prev) => ({ ...prev, phase: "running", runId }))

      const source = new EventSource(researchEventsUrl(runId))
      eventSourceRef.current = source

      source.addEventListener("agent_update", (rawEvent) => {
        const event = JSON.parse((rawEvent as MessageEvent<string>).data) as AgentEvent

        setState((prev) => {
          const next: ResearchRunState = {
            ...prev,
            log: [
              ...prev.log,
              {
                id: `log-${++logIdCounter}`,
                agent: event.agent,
                status: event.status,
                message: event.message,
                timestamp: Date.now(),
              },
            ],
          }

          if (event.status === "error") {
            next.phase = "error"
            next.errorAgent = event.agent
            next.errorMessage = event.message || "The pipeline stopped due to an error."
            return next
          }

          if (event.data.agent_statuses) {
            next.agentStatuses = {
              ...prev.agentStatuses,
              ...(event.data.agent_statuses as Record<PipelineAgent, AgentStatus>),
            }
          }
          if (event.data.papers) next.papers = event.data.papers
          if (event.data.literature_review) next.literatureReview = event.data.literature_review
          if (event.data.research_gaps) next.researchGaps = event.data.research_gaps
          if (event.data.experiment_design) next.experimentDesign = event.data.experiment_design
          if (event.data.generated_code) next.generatedCode = event.data.generated_code
          if (event.data.critic_feedback) next.criticFeedback = event.data.critic_feedback
          if (event.data.critic_iteration !== undefined) next.criticIteration = event.data.critic_iteration
          if (event.data.final_report) next.finalReport = event.data.final_report

          return next
        })
      })

      source.addEventListener("done", () => {
        closeStream()
        setState((prev) => (prev.phase === "error" ? prev : { ...prev, phase: "done" }))
      })

      source.onerror = () => {
        closeStream()
        setState((prev) =>
          prev.phase === "done" || prev.phase === "error"
            ? prev
            : {
                ...prev,
                phase: "error",
                errorMessage: "Lost connection to the AutoNomos backend.",
              }
        )
      }
    },
    [closeStream]
  )

  return { state, start }
}
