"use client"

import * as React from "react"
import { Loader2, Minus, Plus, Sparkles } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"

const MIN_ITERATIONS = 1
const MAX_ITERATIONS = 5
const DEFAULT_ITERATIONS = 3

export function ResearchForm({
  disabled,
  onSubmit,
}: {
  disabled: boolean
  onSubmit: (topic: string, maxCriticIterations: number, targetJournal: string) => void
}) {
  const [topic, setTopic] = React.useState("")
  const [targetJournal, setTargetJournal] = React.useState("")
  const [maxIterations, setMaxIterations] = React.useState(DEFAULT_ITERATIONS)

  function handleSubmit(event: React.FormEvent) {
    event.preventDefault()
    const trimmed = topic.trim()
    if (trimmed.length < 3 || disabled) return
    onSubmit(trimmed, maxIterations, targetJournal.trim())
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-4">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end">
        <div className="flex-1">
          <label htmlFor="research-topic" className="mb-1.5 block text-sm font-medium">
            Research topic
          </label>
          <Input
            id="research-topic"
            value={topic}
            onChange={(event) => setTopic(event.target.value)}
            placeholder="e.g. Few-shot learning for protein folding"
            disabled={disabled}
            minLength={3}
            maxLength={500}
            required
          />
        </div>

        <div className="flex-1">
          <label htmlFor="target-journal" className="mb-1.5 block text-sm font-medium">
            Target journal/venue <span className="font-normal text-muted-foreground">(optional)</span>
          </label>
          <Input
            id="target-journal"
            value={targetJournal}
            onChange={(event) => setTargetJournal(event.target.value)}
            placeholder="e.g. IEEE Transactions on Networking"
            disabled={disabled}
            maxLength={200}
          />
        </div>
      </div>

      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <span id="critic-iterations-label" className="mb-1.5 block text-sm font-medium">
            Critic iterations
          </span>
          <div className="flex items-center gap-1" role="group" aria-labelledby="critic-iterations-label">
            <Button
              type="button"
              variant="outline"
              size="icon"
              disabled={disabled || maxIterations <= MIN_ITERATIONS}
              onClick={() => setMaxIterations((n) => Math.max(MIN_ITERATIONS, n - 1))}
              aria-label="Decrease critic iterations"
            >
              <Minus className="size-4" aria-hidden="true" />
            </Button>
            <span className="w-6 text-center text-sm tabular-nums" aria-live="polite">
              {maxIterations}
            </span>
            <Button
              type="button"
              variant="outline"
              size="icon"
              disabled={disabled || maxIterations >= MAX_ITERATIONS}
              onClick={() => setMaxIterations((n) => Math.min(MAX_ITERATIONS, n + 1))}
              aria-label="Increase critic iterations"
            >
              <Plus className="size-4" aria-hidden="true" />
            </Button>
          </div>
        </div>

        <Button
          type="submit"
          disabled={disabled || topic.trim().length < 3}
          className="gap-2 bg-gradient-to-r from-indigo-500 to-violet-500 text-white hover:from-indigo-400 hover:to-violet-400"
        >
          {disabled ? (
            <Loader2 className="size-4 animate-spin" aria-hidden="true" />
          ) : (
            <Sparkles className="size-4" aria-hidden="true" />
          )}
          {disabled ? "Running..." : "Start Research"}
        </Button>
      </div>
    </form>
  )
}
