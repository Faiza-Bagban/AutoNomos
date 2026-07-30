"use client"

import { motion, useReducedMotion } from "framer-motion"

/**
 * Next.js remounts `template.tsx` on every navigation (unlike layout.tsx,
 * which persists) - giving each route a fresh enter transition without
 * needing client-side route state or an extra library.
 */
export default function Template({ children }: { children: React.ReactNode }) {
  const shouldReduceMotion = useReducedMotion()

  return (
    <motion.div
      initial={shouldReduceMotion ? false : { opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: "easeOut" }}
    >
      {children}
    </motion.div>
  )
}
