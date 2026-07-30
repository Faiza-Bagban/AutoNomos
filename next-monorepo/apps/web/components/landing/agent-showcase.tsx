"use client"

import * as React from "react"
import { motion, useReducedMotion } from "framer-motion"
import { ChevronRight, Code2, FileText, FlaskConical, ShieldCheck, Telescope } from "lucide-react"

import { AnimatedBorder } from "@/components/landing/animated-border"
import { Card, CardContent, CardHeader, CardTitle } from "@workspace/ui/components/card"

const AGENTS = [
  {
    name: "Lit Scout",
    description: "Searches arXiv and Semantic Scholar for papers relevant to your topic.",
    icon: Telescope,
  },
  {
    name: "Experiment Designer",
    description: "Turns the literature into a concrete, actionable experiment plan.",
    icon: FlaskConical,
  },
  {
    name: "Code Generator",
    description: "Writes a runnable implementation of the proposed experiment.",
    icon: Code2,
  },
  {
    name: "Critic",
    description: "Reviews the design and code, looping back revisions until approved.",
    icon: ShieldCheck,
  },
  {
    name: "Writer",
    description: "Compiles everything into a polished final markdown report.",
    icon: FileText,
  },
] as const

export function AgentShowcase() {
  const shouldReduceMotion = useReducedMotion()

  return (
    <section id="pipeline" className="mx-auto max-w-6xl px-6 py-24">
      <div className="mb-14 text-center">
        <h2 className="text-3xl font-semibold tracking-tight sm:text-4xl">
          Five agents, one pipeline
        </h2>
        <p className="mx-auto mt-3 max-w-2xl text-balance text-muted-foreground">
          Each agent has one job and hands off its output to the next — with a self-review
          loop between Code Generator and Critic before the Writer compiles the final report.
        </p>
      </div>

      <div className="flex flex-col items-stretch gap-4 lg:flex-row lg:items-center">
        {AGENTS.map((agent, index) => (
          <React.Fragment key={agent.name}>
            <motion.div
              initial={shouldReduceMotion ? { opacity: 1 } : { opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, margin: "-80px" }}
              transition={{ duration: 0.4, delay: shouldReduceMotion ? 0 : index * 0.08 }}
              className="flex-1"
            >
              <AnimatedBorder className="h-full">
                <Card className="h-full border-0 ring-0">
                  <CardHeader>
                    <div className="mb-2 flex size-10 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-500/15 to-violet-500/15 text-indigo-400">
                      <agent.icon className="size-5" aria-hidden="true" />
                    </div>
                    <CardTitle>{agent.name}</CardTitle>
                  </CardHeader>
                  <CardContent className="text-muted-foreground">{agent.description}</CardContent>
                </Card>
              </AnimatedBorder>
            </motion.div>

            {index < AGENTS.length - 1 && (
              <ChevronRight
                aria-hidden="true"
                className="mx-auto size-5 shrink-0 rotate-90 text-muted-foreground/50 lg:rotate-0"
              />
            )}
          </React.Fragment>
        ))}
      </div>
    </section>
  )
}
