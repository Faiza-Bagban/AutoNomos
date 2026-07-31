import { motion } from "framer-motion"
import Markdown from "react-markdown"

/**
 * No @tailwindcss/typography plugin is installed, so markdown elements are
 * styled directly via descendant arbitrary-variant classes instead of the
 * usual `prose` class - avoids adding a whole plugin for one page. Exported so
 * other markdown-rendering sections (e.g. LiteratureReview) share the same look.
 */
export const MARKDOWN_CLASSES = [
  "[&_h1]:mb-4 [&_h1]:text-2xl [&_h1]:font-semibold [&_h1]:tracking-tight",
  "[&_h2]:mb-3 [&_h2]:mt-8 [&_h2]:text-xl [&_h2]:font-semibold [&_h2]:tracking-tight",
  "[&_h3]:mb-2 [&_h3]:mt-6 [&_h3]:text-lg [&_h3]:font-medium",
  "[&_p]:my-3 [&_p]:leading-relaxed [&_p]:text-muted-foreground",
  "[&_ul]:my-3 [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:my-3 [&_ol]:list-decimal [&_ol]:pl-5",
  "[&_li]:my-1 [&_li]:text-muted-foreground",
  "[&_a]:text-indigo-400 [&_a]:underline [&_a]:underline-offset-4",
  "[&_code]:rounded [&_code]:bg-muted [&_code]:px-1 [&_code]:py-0.5 [&_code]:font-mono [&_code]:text-sm",
  "[&_pre]:my-4 [&_pre]:overflow-x-auto [&_pre]:rounded-lg [&_pre]:bg-muted [&_pre]:p-4",
  "[&_pre_code]:bg-transparent [&_pre_code]:p-0",
  "[&_strong]:text-foreground [&_strong]:font-semibold",
].join(" ")

export function FinalReport({ report }: { report: string }) {
  if (!report) return null

  return (
    <motion.article
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      className={`rounded-xl border border-border/60 bg-card/50 p-6 sm:p-8 ${MARKDOWN_CLASSES}`}
    >
      <Markdown>{report}</Markdown>
    </motion.article>
  )
}
