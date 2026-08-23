"use client"

import * as React from "react"
import dynamic from "next/dynamic"

import { usePrefersReducedMotion } from "@/components/landing/use-prefers-reduced-motion"

const Scene = dynamic(() => import("@/components/landing/scene"), {
  ssr: false,
  loading: () => null,
})

/**
 * Subtle animated 3D background for the landing page hero only. Lazy-loads
 * the three.js/R3F bundle (deferred until the browser is idle, and never at
 * all if the visitor prefers reduced motion) so it can't hurt first paint.
 */
export function AnimatedBackground() {
  const prefersReducedMotion = usePrefersReducedMotion()
  const [shouldMount, setShouldMount] = React.useState(false)

  React.useEffect(() => {
    if (prefersReducedMotion) return

    const idleWindow = window as Window & {
      requestIdleCallback?: (cb: () => void) => number
    }

    if (idleWindow.requestIdleCallback) {
      const id = idleWindow.requestIdleCallback(() => setShouldMount(true))
      return () => {
        ;(window as Window & { cancelIdleCallback?: (id: number) => void }).cancelIdleCallback?.(id)
      }
    }

    const timeout = setTimeout(() => setShouldMount(true), 200)
    return () => clearTimeout(timeout)
  }, [prefersReducedMotion])

  return (
    <div aria-hidden="true" className="absolute inset-0 -z-10 overflow-hidden">
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top,_var(--tw-gradient-stops))] from-indigo-500/15 via-background to-background" />
      {shouldMount && !prefersReducedMotion && (
        <div className="absolute inset-0">
          <Scene />
        </div>
      )}
      <div className="absolute inset-0 bg-[linear-gradient(to_bottom,transparent,var(--background))]" />
    </div>
  )
}
