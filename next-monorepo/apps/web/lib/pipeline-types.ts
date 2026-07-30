export const AGENT_ORDER = [
  "lit_scout",
  "experiment_designer",
  "code_generator",
  "critic",
  "writer",
] as const

export type PipelineAgent = (typeof AGENT_ORDER)[number]

export type AgentStatus = "pending" | "running" | "complete" | "error"

export interface Paper {
  title: string
  authors: string[]
  abstract: string
  url: string
  source: string
  published: string
  venue?: string
}

export interface CriticFeedback {
  iteration: number
  approved: boolean
  comments: string
}

export interface AgentEventData {
  agent_statuses?: Record<string, AgentStatus>
  papers?: Paper[]
  experiment_design?: string
  generated_code?: string
  critic_feedback?: CriticFeedback[]
  critic_iteration?: number
  final_report?: string
}

export interface AgentEvent {
  run_id: string
  agent: string
  status: AgentStatus
  message: string
  data: AgentEventData
}
