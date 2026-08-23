/* eslint-disable react/no-unknown-property -- react-three-fiber JSX intrinsics (attach, args, etc.) aren't real DOM props */
"use client"

import * as React from "react"
import { useFrame } from "@react-three/fiber"
import * as THREE from "three"

const PARTICLE_COUNT = 900

// Computed once at module load (not during render), so it's a stable
// reference and never trips the "impure Math.random during render" check.
function buildParticlePositions(): Float32Array {
  const positions = new Float32Array(PARTICLE_COUNT * 3)
  for (let i = 0; i < PARTICLE_COUNT; i++) {
    const radius = 4 + Math.random() * 4
    const theta = Math.random() * Math.PI * 2
    const phi = Math.acos(2 * Math.random() - 1)

    positions[i * 3] = radius * Math.sin(phi) * Math.cos(theta)
    positions[i * 3 + 1] = radius * Math.sin(phi) * Math.sin(theta)
    positions[i * 3 + 2] = radius * Math.cos(phi)
  }
  return positions
}

const PARTICLE_POSITIONS = buildParticlePositions()

function Particles() {
  const pointsRef = React.useRef<THREE.Points>(null)

  useFrame((_, delta) => {
    if (!pointsRef.current) return
    pointsRef.current.rotation.y += delta * 0.02
    pointsRef.current.rotation.x += delta * 0.006
  })

  return (
    <points ref={pointsRef}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[PARTICLE_POSITIONS, 3]} />
      </bufferGeometry>
      <pointsMaterial
        size={0.035}
        color="#8b8ff5"
        transparent
        opacity={0.55}
        sizeAttenuation
        depthWrite={false}
      />
    </points>
  )
}

function CoreGeometry() {
  const meshRef = React.useRef<THREE.Mesh>(null)

  useFrame((_, delta) => {
    if (!meshRef.current) return
    meshRef.current.rotation.y += delta * 0.08
    meshRef.current.rotation.x += delta * 0.04
  })

  return (
    <mesh ref={meshRef}>
      <icosahedronGeometry args={[1.6, 1]} />
      <meshBasicMaterial color="#6d6ee8" wireframe transparent opacity={0.35} />
    </mesh>
  )
}

export function ParticleField() {
  return (
    <>
      <ambientLight intensity={0.4} />
      <Particles />
      <CoreGeometry />
    </>
  )
}
