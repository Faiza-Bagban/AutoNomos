import { BookOpen, Code2, FileText, FlaskConical, ShieldCheck, Telescope } from "lucide-react"

import type { PipelineAgent } from "@/lib/pipeline-types"

export const AGENT_META: Record<PipelineAgent, { label: string; icon: typeof Telescope }> = {
  lit_scout: { label: "Lit Scout", icon: Telescope },
  literature_reviewer: { label: "Literature Reviewer", icon: BookOpen },
  experiment_designer: { label: "Experiment Designer", icon: FlaskConical },
  code_generator: { label: "Code Generator", icon: Code2 },
  critic: { label: "Critic", icon: ShieldCheck },
  writer: { label: "Writer", icon: FileText },
}
