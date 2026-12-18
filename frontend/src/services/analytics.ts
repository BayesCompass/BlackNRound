import type { AnalyticsBoard, AnalyticsTab } from "../types/analytics"
import { api } from "./api"

export async function fetchAnalytics(params: {
  tab: AnalyticsTab
  period: string
  start?: string
  end?: string
  brand?: string
  size?: string
  weekday?: string
}): Promise<AnalyticsBoard> {
  const response = await api.get<AnalyticsBoard>("/analytics", { params })
  return response.data
}

export async function logAnalyticsCall(callKey: string, outcome: string): Promise<{ call_key: string; outcome: string }> {
  const response = await api.post<{ call_key: string; outcome: string }>("/analytics/calls", {
    call_key: callKey,
    outcome,
  })
  return response.data
}
