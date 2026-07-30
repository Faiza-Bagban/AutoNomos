"use client"

import * as React from "react"
import Link from "next/link"
import { motion, useReducedMotion, type Variants } from "framer-motion"
import { ArrowRight, ExternalLink, Sparkles } from "lucide-react"

import { AnimatedBackground } from "@/components/landing/animated-background"
import { Spotlight } from "@/components/landing/spotlight"
import { buttonVariants } from "@workspace/ui/components/button"
import { cn } from "@workspace/ui/lib/utils"

const GITHUB_URL = "https://github.com/Faiza-Bagban/AutoNomos"

export function Hero() {
  const shouldReduceMotion = useReducedMotion()

  const container: Variants = {
    hidden: {},
    show: {
      transition: shouldReduceMotion ? {} : { staggerChildren: 0.12, delayChildren: 0.05 },
    },
  }

  const item: Variants = shouldReduceMotion
    ? { hidden: { opacity: 1 }, show: { opacity: 1 } }
    : {
        hidden: { opacity: 0, y: 16 },
        show: { opacity: 1, y: 0, transition: { duration: 0.5, ease: "easeOut" } },
      }

  return (
    <section className="relative flex min-h-svh items-center justify-center overflow-hidden px-6 py-24">
      <AnimatedBackground />

      <Spotlight className="mx-auto w-full max-w-3xl rounded-3xl">
        <motion.div
          variants={container}
          initial="hidden"
          animate="show"
          className="flex flex-col items-center gap-6 text-center"
        >
          <motion.div
            variants={item}
            className="inline-flex items-center gap-1.5 rounded-full border border-border/60 bg-background/60 px-3 py-1 text-xs font-medium text-muted-foreground backdrop-blur-sm"
          >
            <Sparkles className="size-3.5 text-indigo-400" aria-hidden="true" />
            Multi-agent research copilot
          </motion.div>

          <motion.h1
            variants={item}
            className="text-balance bg-gradient-to-b from-foreground to-foreground/70 bg-clip-text text-4xl font-semibold tracking-tight text-transparent sm:text-5xl md:text-6xl"
          >
            From research question to finished report — autonomously.
          </motion.h1>

          <motion.p
            variants={item}
            className="text-balance max-w-xl text-base text-muted-foreground sm:text-lg"
          >
            Lit Scout, Experiment Designer, Code Generator, Critic, and Writer collaborate in
            real time — searching the literature, designing experiments, writing code,
            self-reviewing, and compiling the final report.
          </motion.p>

          <motion.div variants={item} className="flex flex-wrap items-center justify-center gap-3">
            <Link
              href="/research"
              className={cn(buttonVariants({ size: "lg" }), "gap-2 bg-gradient-to-r from-indigo-500 to-violet-500 text-white hover:from-indigo-400 hover:to-violet-400")}
            >
              Start a research run
              <ArrowRight className="size-4" aria-hidden="true" />
            </Link>
            <Link
              href="#pipeline"
              className={cn(buttonVariants({ variant: "outline", size: "lg" }), "gap-2")}
            >
              See how it works
            </Link>
            <Link
              href={GITHUB_URL}
              target="_blank"
              rel="noreferrer"
              className={cn(buttonVariants({ variant: "ghost", size: "lg" }), "gap-2")}
            >
              <ExternalLink className="size-4" aria-hidden="true" />
              GitHub
            </Link>
          </motion.div>
        </motion.div>
      </Spotlight>
    </section>
  )
}
