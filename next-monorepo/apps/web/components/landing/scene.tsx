"use client"

import * as React from "react"
import { Canvas } from "@react-three/fiber"

import { ParticleField } from "@/components/landing/particle-field"

/**
 * Dynamically imported (ssr:false) from hero.tsx so the three.js/R3F bundle
 * never ships in the initial server-rendered HTML or blocks first paint.
 */
export default function Scene() {
  return (
    <Canvas
      dpr={[1, 1.5]}
      camera={{ position: [0, 0, 9], fov: 45 }}
      gl={{ antialias: true, alpha: true }}
    >
      <ParticleField />
    </Canvas>
  )
}
