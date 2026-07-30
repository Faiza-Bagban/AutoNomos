import { AgentShowcase } from "@/components/landing/agent-showcase"
import { Hero } from "@/components/landing/hero"
import { SiteFooter } from "@/components/landing/site-footer"

export default function Page() {
  return (
    <main>
      <Hero />
      <AgentShowcase />
      <SiteFooter />
    </main>
  )
}
