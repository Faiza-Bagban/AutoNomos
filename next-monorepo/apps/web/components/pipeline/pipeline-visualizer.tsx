import * as React from "react"

import { AgentNode } from "@/components/pipeline/agent-node"
import { PipelineEdge } from "@/components/pipeline/pipeline-edge"
import { AGENT_ORDER } from "@/lib/pipeline-types"
import type { AgentStatus, PipelineAgent } from "@/lib/pipeline-types"

export function PipelineVisualizer({
  agentStatuses,
  criticIteration,
}: {
  agentStatuses: Record<PipelineAgent, AgentStatus>
  criticIteration: number
}) {
  return (
    <div
      role="list"
      aria-label="Agent pipeline status"
      className="flex flex-col items-center gap-2 rounded-2xl border border-border/60 bg-card/40 p-6 sm:flex-row sm:justify-between sm:gap-0"
    >
      {AGENT_ORDER.map((agent, index) => (
        <React.Fragment key={agent}>
          <AgentNode
            agent={agent}
            status={agentStatuses[agent]}
            iteration={agent === "critic" && criticIteration > 0 ? criticIteration : undefined}
          />
          {index < AGENT_ORDER.length - 1 && (
            <PipelineEdge active={agentStatuses[AGENT_ORDER[index + 1]!] === "running"} />
          )}
        </React.Fragment>
      ))}
    </div>
  )
}
