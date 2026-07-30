"use client"

import * as React from "react"
import { AnimatePresence, motion } from "framer-motion"

import type { LogEntry } from "@/hooks/use-research-run"
import { AGENT_META } from "@/lib/agent-meta"
import type { PipelineAgent } from "@/lib/pipeline-types"
import { cn } from "@workspace/ui/lib/utils"

function formatTime(timestamp: number) {
  return new Date(timestamp).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  })
}

function agentLabel(agent: string) {
  return AGENT_META[agent as PipelineAgent]?.label ?? agent
}

export function LiveLog({ entries }: { entries: LogEntry[] }) {
  const containerRef = React.useRef<HTMLOListElement>(null)

  React.useEffect(() => {
    const el = containerRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [entries.length])

  if (entries.length === 0) return null

  return (
    <ol
      ref={containerRef}
      className="flex max-h-56 flex-col gap-1.5 overflow-y-auto rounded-lg border border-border/60 bg-card/40 p-3 font-mono text-xs"
      aria-label="Pipeline activity log"
      aria-live="polite"
    >
      <AnimatePresence initial={false}>
        {entries.map((entry) => (
          <motion.li
            key={entry.id}
            initial={{ opacity: 0, y: -6 }}
            animate={{ opacity: 1, y: 0 }}
            className="flex flex-wrap items-baseline gap-x-2"
          >
            <span className="text-muted-foreground">{formatTime(entry.timestamp)}</span>
            <span
              className={cn(
                "font-medium",
                entry.status === "error" ? "text-destructive" : "text-indigo-400"
              )}
            >
              {agentLabel(entry.agent)}
            </span>
            <span className="text-muted-foreground">
              {entry.status === "error" ? entry.message : "completed"}
            </span>
          </motion.li>
        ))}
      </AnimatePresence>
    </ol>
  )
}
