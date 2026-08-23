"use client"

import * as React from "react"
import { motion, useMotionTemplate, useMotionValue } from "framer-motion"

import { cn } from "@workspace/ui/lib/utils"

/**
 * Cursor-following radial glow, inspired by aceternity.com's spotlight
 * pattern but built from scratch. Purely decorative (aria-hidden) and
 * mouse-only — has no effect on keyboard navigation or focus order.
 */
export function Spotlight({
  className,
  children,
}: {
  className?: string
  children: React.ReactNode
}) {
  const mouseX = useMotionValue(0)
  const mouseY = useMotionValue(0)

  function onMouseMove(event: React.MouseEvent<HTMLDivElement>) {
    const bounds = event.currentTarget.getBoundingClientRect()
    mouseX.set(event.clientX - bounds.left)
    mouseY.set(event.clientY - bounds.top)
  }

  const background = useMotionTemplate`radial-gradient(500px circle at ${mouseX}px ${mouseY}px, rgba(99, 102, 241, 0.18), transparent 80%)`

  return (
    <div onMouseMove={onMouseMove} className={cn("group relative", className)}>
      <motion.div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 z-0 opacity-0 transition-opacity duration-500 group-hover:opacity-100"
        style={{ background }}
      />
      <div className="relative z-10">{children}</div>
    </div>
  )
}
