"use client"

import { motion } from "framer-motion"

/**
 * Connector between two agent nodes. Glows and pulses while data is
 * actively flowing into the next node - orientation-agnostic (works for
 * both the horizontal desktop layout and the vertical mobile stack)
 * rather than a directional dot, which would need separate horizontal/
 * vertical travel animations.
 */
export function PipelineEdge({ active }: { active: boolean }) {
  return (
    <div
      aria-hidden="true"
      className="relative h-6 w-px shrink-0 bg-border sm:h-px sm:w-10 sm:flex-1"
    >
      {active && (
        <motion.div
          className="absolute inset-0 bg-gradient-to-b from-transparent via-indigo-400 to-transparent sm:bg-gradient-to-r"
          initial={{ opacity: 0.3 }}
          animate={{ opacity: [0.3, 1, 0.3] }}
          transition={{ duration: 1.1, repeat: Infinity, ease: "easeInOut" }}
        />
      )}
    </div>
  )
}
