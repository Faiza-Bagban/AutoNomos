import Link from "next/link"
import { ExternalLink } from "lucide-react"

const STACK = ["Next.js", "FastAPI", "LangGraph", "Ollama", "Chroma"]

export function SiteFooter() {
  return (
    <footer className="border-t border-border/60">
      <div className="mx-auto flex max-w-6xl flex-col items-center gap-4 px-6 py-10 text-sm text-muted-foreground sm:flex-row sm:justify-between">
        <p>Built with {STACK.join(" · ")}</p>
        <Link
          href="https://github.com/Faiza-Bagban/AutoNomos"
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center gap-1.5 transition-colors hover:text-foreground"
        >
          <ExternalLink className="size-4" aria-hidden="true" />
          Faiza-Bagban/AutoNomos
        </Link>
      </div>
    </footer>
  )
}
