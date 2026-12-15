import type { BuyAheadRequest, BuyAheadResponse } from "../types/buyAhead"
import { api } from "./api"

export async function runBuyAhead(body: BuyAheadRequest, signal?: AbortSignal): Promise<BuyAheadResponse> {
  const response = await api.post<BuyAheadResponse>("/simulation/buy-ahead", body, { signal })
  return response.data
}
