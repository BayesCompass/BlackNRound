import type { ComplaintBoard } from "../types/complaints"
import type { PurchaseHistory } from "../types/billing"
import { api } from "./api"

export async function fetchComplaints(): Promise<ComplaintBoard> {
  const response = await api.get<ComplaintBoard>("/complaints")
  return response.data
}

export async function saveComplaint(body: Record<string, unknown>): Promise<ComplaintBoard> {
  const response = await api.post<ComplaintBoard>("/complaints", body)
  return response.data
}

export async function updateComplaint(id: number, body: Record<string, unknown>): Promise<ComplaintBoard> {
  const response = await api.patch<ComplaintBoard>(`/complaints/${id}`, body)
  return response.data
}

export async function fetchComplaintPurchaseHistory(params: {
  customer_id?: number
  phone?: string
  page?: number
  page_size?: number
}): Promise<PurchaseHistory> {
  const response = await api.get<PurchaseHistory>("/complaints/purchase-history", { params })
  return response.data
}

export async function searchComplaintCustomers(query: string): Promise<{ items: { id: number; name: string; mobile: string | null; source_customer_id: string | null }[] }> {
  const response = await api.get("/complaints/customers", { params: { q: query } })
  return response.data
}
