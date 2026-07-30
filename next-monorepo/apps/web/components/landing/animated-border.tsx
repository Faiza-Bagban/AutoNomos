import * as React from "react"

import { cn } from "@workspace/ui/lib/utils"

/**
 * Wraps children in a slowly rotating conic-gradient border, inspired by
 * magicui.design's "border beam" pattern but built from scratch with a
 * plain CSS animation (no JS) so it costs nothing at runtime.
 */
export function AnimatedBorder({
  className,
  children,
}: {
  className?: string
  children: React.ReactNode
}) {
  return (
    <div className={cn("group relative isolate overflow-hidden rounded-xl p-px", className)}>
      <div
        aria-hidden="true"
        className="absolute inset-[-100%] animate-[spin_6s_linear_infinite] bg-[conic-gradient(from_0deg,transparent_0_70%,#6366f1_85%,#a78bfa_92%,transparent_100%)] opacity-50 transition-opacity duration-300 group-hover:opacity-100"
      />
      <div className="relative rounded-[inherit] bg-card">{children}</div>
    </div>
  )
}
