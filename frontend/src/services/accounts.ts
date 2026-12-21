import type { GstSummary } from "../types/accounts"
import { api } from "./api"

export async function fetchGstSummary(period?: string): Promise<GstSummary> {
  const response = await api.get<GstSummary>("/accounts/gst", {
    params: period ? { period } : undefined,
  })
  return response.data
}

export async function saveGstSummary(body: {
  gst_filing: "Monthly" | "Quarterly"
  ca_name: string
  ca_email: string
}): Promise<GstSummary> {
  const response = await api.put<GstSummary>("/accounts/gst", body)
  return response.data
}
