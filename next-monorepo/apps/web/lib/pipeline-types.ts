export const AGENT_ORDER = [
  "lit_scout",
  "literature_reviewer",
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

export interface PaperNote {
  paper_index: number
  contribution: string
  method: string
  dataset_domain: string
  key_result: string
  limitation: string
}

export interface CriticFeedback {
  iteration: number
  approved: boolean
  comments: string
}

export interface AgentEventData {
  agent_statuses?: Record<string, AgentStatus>
  papers?: Paper[]
  paper_notes?: PaperNote[]
  literature_review?: string
  research_gaps?: string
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
