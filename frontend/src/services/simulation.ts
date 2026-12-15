import type { ForecastRequest, ForecastResponse } from "../types/simulation"
import { api } from "./api"

export async function runForecast(body: ForecastRequest, signal?: AbortSignal): Promise<ForecastResponse> {
  const response = await api.post<ForecastResponse>("/simulation/forecast", body, { signal })
  return response.data
}
