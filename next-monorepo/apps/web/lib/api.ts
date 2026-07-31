const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"

export class ApiError extends Error {}

export interface StartResearchResponse {
  run_id: string
  status: string
}

export async function startResearch(
  topic: string,
  maxCriticIterations: number,
  targetJournal: string = ""
): Promise<StartResearchResponse> {
  let response: Response
  try {
    response = await fetch(`${API_URL}/api/research`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        topic,
        max_critic_iterations: maxCriticIterations,
        target_journal: targetJournal,
      }),
    })
  } catch (cause) {
    const reason = cause instanceof Error ? cause.message : String(cause)
    throw new ApiError(`Could not reach the AutoNomos backend at ${API_URL}: ${reason}`)
  }

  if (!response.ok) {
    const body = await response.text().catch(() => "")
    throw new ApiError(`Failed to start research run (${response.status}): ${body}`)
  }

  return response.json() as Promise<StartResearchResponse>
}

export function researchEventsUrl(runId: string): string {
  return `${API_URL}/api/research/${runId}/events`
}

export function researchExportUrl(runId: string): string {
  return `${API_URL}/api/research/${runId}/export`
}
