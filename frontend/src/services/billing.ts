import type { BillHistoryItem, BillingBoard, CustomerIntelligence, CustomerLookup, Invoice, PurchaseHistory } from "../types/billing"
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

export async function fetchPurchaseHistory(params: {
  customer_id?: number
  phone?: string
  page?: number
  page_size?: number
}): Promise<PurchaseHistory> {
  const response = await api.get<PurchaseHistory>("/billing/purchase-history", { params })
  return response.data
}

export async function fetchCustomerIntelligence(
  customerId: number,
  params: { size?: string; vehicle_no?: string } = {},
): Promise<CustomerIntelligence> {
  const query: { size?: string; vehicle_no?: string } = {}
  const size = params.size?.trim()
  const vehicleNo = params.vehicle_no?.trim()
  if (size) query.size = size
  if (vehicleNo) query.vehicle_no = vehicleNo
  const response = await api.get<CustomerIntelligence>(`/billing/customers/${customerId}/intelligence`, { params: query })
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
