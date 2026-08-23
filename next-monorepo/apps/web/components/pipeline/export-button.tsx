import { Download } from "lucide-react"

import { buttonVariants } from "@workspace/ui/components/button"

export function ExportButton({ exportUrl }: { exportUrl: string }) {
  return (
    <a
      href={exportUrl}
      className={buttonVariants({ variant: "outline", className: "gap-2" })}
    >
      <Download className="size-4" aria-hidden="true" />
      Download LaTeX Package (.zip)
    </a>
  )
}
