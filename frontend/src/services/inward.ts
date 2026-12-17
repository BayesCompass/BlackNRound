import type { InwardBoard } from "../types/inward"
import { api } from "./api"

export async function fetchInward(): Promise<InwardBoard> {
  const response = await api.get<InwardBoard>("/inward")
  return response.data
}

export async function postInvoice(body: {
  supplier_id: number
  invoice_number: string
  invoice_date: string
  paid_now: boolean
  lines: {
    product_id: number
    description: string
    quantity: number
    rate: number
    trade_percent: number
    dot: string
    location_id: number
  }[]
}): Promise<InwardBoard> {
  const response = await api.post<InwardBoard>("/inward/invoices", body)
  return response.data
}

export async function recordPayment(
  invoiceId: number,
  body: { amount: number; mode: string; reference: string },
): Promise<InwardBoard> {
  const response = await api.post<InwardBoard>(`/inward/invoices/${invoiceId}/payments`, body)
  return response.data
}

export async function recordCreditNote(body: {
  supplier_id: number
  reference: string
  reason: string
  amount: number
  adjustment: string
  purchase_invoice_id: number | null
  scheme_id: number | null
}): Promise<InwardBoard> {
  const response = await api.post<InwardBoard>("/inward/credit-notes", body)
  return response.data
}

export async function addExpense(body: { head: string; amount: number; note: string }): Promise<InwardBoard> {
  const response = await api.post<InwardBoard>("/inward/expenses", body)
  return response.data
}
