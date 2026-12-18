import type { BillHistoryItem, BillingBoard, CustomerLookup, Invoice } from "../types/billing"
import { api } from "./api"

export async function fetchBilling(): Promise<BillingBoard> {
  const response = await api.get<BillingBoard>("/billing")
  return response.data
}

export async function fetchBills(): Promise<{ items: BillHistoryItem[] }> {
  const response = await api.get<{ items: BillHistoryItem[] }>("/billing/bills")
  return response.data
}

export async function lookupCustomer(phone: string): Promise<CustomerLookup> {
  const response = await api.get<CustomerLookup>(`/billing/customers/${phone}`)
  return response.data
}

export async function searchCustomers(query: string): Promise<{ items: { id: number; name: string; mobile: string | null; segment: string; source_customer_id: string | null; needs_review: boolean }[] }> {
  const response = await api.get("/billing/customer-search", { params: { q: query } })
  return response.data
}

export async function fetchCustomerRecord(customerId: number): Promise<CustomerLookup> {
  const response = await api.get<CustomerLookup>(`/billing/customer-records/${customerId}`)
  return response.data
}

export async function lookupVehicle(vehicleNo: string): Promise<CustomerLookup> {
  const response = await api.get<CustomerLookup>(`/billing/vehicles/${encodeURIComponent(vehicleNo)}`)
  return response.data
}

export async function saveBill(body: Record<string, unknown>): Promise<Invoice> {
  const response = await api.post<Invoice>("/billing/bills", body)
  return response.data
}

export async function fetchBill(id: number): Promise<Invoice> {
  const response = await api.get<Invoice>(`/billing/bills/${id}`)
  return response.data
}

export async function saveLostSale(body: Record<string, unknown>): Promise<{ message: string }> {
  const response = await api.post<{ message: string }>("/billing/lost-sales", body)
  return response.data
}
