import type { InwardBoard } from "../types/inward"
import { api } from "./api"

export async function fetchInward(): Promise<InwardBoard> {
  const response = await api.get<InwardBoard>("/inward")
  return response.data
}

export type InvoiceExtraction = {
  document_id: number
  file_name: string
  status: string
  message: string
  supplier_id: number | null
  supplier_matched: boolean
  supplier_gstin: string
  invoice_number: string
  invoice_date: string
  due_date: string
  purchase_order: string
  purchase_order_id: number | null
  purchase_order_lines: { id: number; product_id: number; outstanding: number }[]
  supplier_name: string
  taxable_amount: number | null
  gst_amount: number | null
  invoice_total: number | null
  amount_paid: number | null
  outstanding: number | null
  cgst: number | null
  sgst: number | null
  igst: number | null
  low_confidence: string[]
  lines: {
    description: string
    size: string
    quantity: number | null
    rate: number | null
    discount_percent: number | null
    gst_rate: number | null
    hsn: string
    product_id: number | null
    match: string
    confidence: string
  }[]
}

export async function uploadInvoice(file: File): Promise<InvoiceExtraction> {
  const body = new FormData()
  body.append("file", file)
  const response = await api.post<InvoiceExtraction>("/inward/documents", body, { timeout: 30000 })
  return response.data
}

export async function postInvoice(body: {
  supplier_id: number
  invoice_number: string
  invoice_date: string
  paid_now: boolean
  purchase_order_id?: number | null
  due_date?: string | null
  document_id?: number | null
  idempotency_key?: string
  lines: {
    product_id: number
    description: string
    quantity: number
    rate: number
    trade_percent: number
    dot: string
    location_id: number
    purchase_order_line_id?: number | null
    hsn?: string
    gst_rate?: number | null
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
