"use client"

import { AnimatePresence, motion } from "framer-motion"
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react"

import { AGENT_META } from "@/lib/agent-meta"
import type { AgentStatus, PipelineAgent } from "@/lib/pipeline-types"
import { cn } from "@workspace/ui/lib/utils"

const RING_CLASS: Record<AgentStatus, string> = {
  pending: "ring-border",
  running: "ring-indigo-500",
  complete: "ring-emerald-500",
  error: "ring-destructive",
}

const ICON_CLASS: Record<AgentStatus, string> = {
  pending: "text-muted-foreground/50",
  running: "text-indigo-400",
  complete: "text-emerald-400",
  error: "text-destructive",
}

export function AgentNode({
  agent,
  status,
  iteration,
}: {
  agent: PipelineAgent
  status: AgentStatus
  iteration?: number
}) {
  const meta = AGENT_META[agent]
  const Icon = meta.icon

  return (
    <div
      className="flex flex-col items-center gap-2 text-center"
      role="listitem"
      aria-label={`${meta.label}: ${status}`}
    >
      <div className="relative">
        <motion.div
          animate={status === "running" ? { scale: [1, 1.08, 1] } : { scale: 1 }}
          transition={
            status === "running"
              ? { duration: 1.4, repeat: Infinity, ease: "easeInOut" }
              : { duration: 0.2 }
          }
          className={cn(
            "flex size-14 items-center justify-center rounded-full bg-card ring-2 transition-colors",
            RING_CLASS[status]
          )}
        >
          <Icon className={cn("size-6", ICON_CLASS[status])} aria-hidden="true" />
        </motion.div>

        <AnimatePresence mode="wait">
          {status === "running" && (
            <motion.span
              key="running"
              initial={{ opacity: 0, scale: 0.6 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.6 }}
              transition={{ duration: 0.15 }}
              className="absolute -right-1 -top-1 flex size-4 items-center justify-center rounded-full bg-background"
            >
              <Loader2 className="size-4 animate-spin text-indigo-400" aria-hidden="true" />
            </motion.span>
          )}
          {status === "complete" && (
            <motion.span
              key="complete"
              initial={{ opacity: 0, scale: 0.6 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.6 }}
              transition={{ duration: 0.15 }}
              className="absolute -right-1 -top-1 flex size-4 items-center justify-center rounded-full bg-background"
            >
              <CheckCircle2 className="size-4 text-emerald-400" aria-hidden="true" />
            </motion.span>
          )}
          {status === "error" && (
            <motion.span
              key="error"
              initial={{ opacity: 0, scale: 0.6 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.6 }}
              transition={{ duration: 0.15 }}
              className="absolute -right-1 -top-1 flex size-4 items-center justify-center rounded-full bg-background"
            >
              <AlertCircle className="size-4 text-destructive" aria-hidden="true" />
            </motion.span>
          )}
        </AnimatePresence>

        {iteration ? (
          <span
            className="absolute -bottom-1 -right-1 flex size-4 items-center justify-center rounded-full bg-violet-500 text-[10px] font-medium text-white"
            aria-label={`iteration ${iteration}`}
          >
            {iteration}
          </span>
        ) : null}
      </div>

      <span className="text-xs font-medium text-foreground sm:text-sm">{meta.label}</span>
    </div>
  )
}
