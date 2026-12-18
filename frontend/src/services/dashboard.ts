import { api } from "./api"
import type { DashboardSnapshot } from "../types/dashboard"

export async function fetchDashboard(signal?: AbortSignal): Promise<DashboardSnapshot> {
  const response = await api.get<DashboardSnapshot>("/dashboard", { signal })
  return response.data
}
