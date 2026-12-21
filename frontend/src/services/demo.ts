import { api } from "./api"

export async function fetchDemoMode(): Promise<boolean> {
  const response = await api.get<{ enabled: boolean }>("/demo-mode")
  return response.data.enabled === true
}
