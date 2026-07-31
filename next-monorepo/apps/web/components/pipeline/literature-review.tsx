import { motion } from "framer-motion"
import Markdown from "react-markdown"

import { MARKDOWN_CLASSES } from "@/components/pipeline/final-report"

export function LiteratureReview({
  review,
  gaps,
}: {
  review: string
  gaps: string
}) {
  if (!review && !gaps) return null

  return (
    <motion.section
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      aria-label="Literature review and research gaps"
      className={`rounded-xl border border-border/60 bg-card/50 p-6 sm:p-8 ${MARKDOWN_CLASSES}`}
    >
      {review && (
        <>
          <h2 className="mb-3 text-lg font-medium text-foreground">Literature Review</h2>
          <Markdown>{review}</Markdown>
        </>
      )}

      {gaps && (
        <>
          <h2 className="mb-3 mt-8 text-lg font-medium text-foreground">Research Gaps</h2>
          <Markdown>{gaps}</Markdown>
        </>
      )}
    </motion.section>
  )
}
