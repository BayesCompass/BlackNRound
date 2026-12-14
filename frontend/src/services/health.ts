import { api } from "./api"
import type { HealthReport } from "../types/health"

export async function fetchHealth(signal: AbortSignal): Promise<HealthReport> {
  const response = await api.get<HealthReport>("/health", {
    signal,
    validateStatus: (status) => status === 200 || status === 503,
  })
  return response.data
}
