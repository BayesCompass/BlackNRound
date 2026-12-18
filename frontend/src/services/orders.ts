import { api } from "./api"

export type OrderLine = {
  id: number
  product_id: number
  brand_name: string
  size: string
  pattern: string
  quantity: number
  received?: number
  outstanding?: number
  unit_cost?: number
  unit_price?: number
  amount?: number
}

export type PurchaseOrder = {
  id: number
  number: string
  supplier_id: number
  supplier_name: string
  supplier_gstin: string
  supplier_phone: string
  supplier_email: string
  ordered_at: string
  expected_at: string | null
  status: string
  notes: string
  total: number
  paid: number
  outstanding: number
  lines: OrderLine[]
  invoices: { id: number; invoice_number: string }[]
  payments: { id: number; amount: number; mode: string; reference: string; paid_on: string }[]
  history: { from_status: string; to_status: string; detail: string; at: string }[]
}

export type SalesOrder = {
  id: number
  number: string
  customer_name: string
  phone: string | null
  email: string
  company_name: string
  customer_details: string
  ordered_at: string
  fulfil_at: string | null
  status: string
  notes: string
  discount_percent: number
  taxable: number
  gst: number
  total: number
  paid: number
  outstanding: number
  sales_bill_id: number | null
  bill_number: string | null
  email_status: string
  email_sent_at: string | null
  email_error: string
  emails?: { id: number; status: string; recipient: string; error: string; sent_at: string | null; created_at: string }[]
  lines: OrderLine[]
  payments: { id: number; amount: number; mode: string; reference: string; paid_on: string }[]
  history: { from_status: string; to_status: string; detail: string; at: string }[]
}

export type OrderProduct = {
  id: number
  brand_code: string
  brand_name: string
  size: string
  pattern: string
  invoice: number | null
  selling: number | null
  stock: number
}

export type OrderBoard = {
  purchase_orders: PurchaseOrder[]
  sales_orders: SalesOrder[]
  email_configured: boolean
  products: OrderProduct[]
  suppliers: { id: number; name: string; gstin: string; phone: string; email: string; credit_days: number; brands: string[] }[]
}

export type OpeningProduct = {
  product_id: number
  brand_code: string
  brand_name: string
  size: string
  pattern: string
  load_index: number
  speed_rating: string
  here_now: number
  selling_price: number | null
  suggested_cost: number | null
}

export type OpeningBrand = {
  code: string
  name: string
}

export type OpeningSheet = {
  location_id: number
  location_name: string
  brands: OpeningBrand[]
  products: OpeningProduct[]
  location_quantity: number
  location_value: number
  stock_quantity: number
  stock_value: number
  message?: string | null
  replayed?: boolean
}

export async function fetchOrders(): Promise<OrderBoard> {
  const response = await api.get<OrderBoard>("/orders")
  return response.data
}

export async function searchOrderCustomers(query: string): Promise<{ items: { id: number; name: string; mobile: string | null; source_customer_id: string | null }[] }> {
  const response = await api.get("/orders/customers", { params: { q: query } })
  return response.data
}

export async function createPurchaseOrder(body: Record<string, unknown>): Promise<{ order: PurchaseOrder }> {
  const response = await api.post<{ order: PurchaseOrder }>("/orders/purchase", body)
  return response.data
}

export async function updatePurchaseOrder(id: number, body: Record<string, unknown>): Promise<{ order: PurchaseOrder }> {
  const response = await api.patch<{ order: PurchaseOrder }>(`/orders/purchase/${id}`, body)
  return response.data
}

export async function changePurchaseStatus(id: number, status: string): Promise<{ order: PurchaseOrder }> {
  const response = await api.post<{ order: PurchaseOrder }>(`/orders/purchase/${id}/status`, { status })
  return response.data
}

export async function payPurchaseOrder(id: number, body: Record<string, unknown>): Promise<{ order: PurchaseOrder }> {
  const response = await api.post<{ order: PurchaseOrder }>(`/orders/purchase/${id}/payments`, body)
  return response.data
}

export async function receivePurchaseOrder(id: number): Promise<{ order: PurchaseOrder; lines: OrderLine[] }> {
  const response = await api.get<{ order: PurchaseOrder; lines: OrderLine[] }>(`/orders/purchase/${id}/receive`)
  return response.data
}

export async function createSalesOrder(body: Record<string, unknown>): Promise<{ order: SalesOrder }> {
  const response = await api.post<{ order: SalesOrder }>("/orders/sales", body)
  return response.data
}

export async function changeSalesStatus(id: number, status: string): Promise<{ order: SalesOrder }> {
  const response = await api.post<{ order: SalesOrder }>(`/orders/sales/${id}/status`, { status })
  return response.data
}

export async function paySalesOrder(id: number, body: Record<string, unknown>): Promise<{ order: SalesOrder }> {
  const response = await api.post<{ order: SalesOrder }>(`/orders/sales/${id}/payments`, body)
  return response.data
}

export async function emailSalesOrder(id: number, idempotencyKey: string): Promise<{ order: SalesOrder; attempt: { status: string; error: string } }> {
  const response = await api.post<{ order: SalesOrder; attempt: { status: string; error: string } }>(
    `/orders/sales/${id}/email`,
    { idempotency_key: idempotencyKey },
    { timeout: 30000 },
  )
  return response.data
}

export async function billSalesOrder(id: number): Promise<{ order: SalesOrder; bill: { number: string } }> {
  const response = await api.post<{ order: SalesOrder; bill: { number: string } }>(`/orders/sales/${id}/bill`, {})
  return response.data
}

export async function fetchOpeningStock(locationId: number): Promise<OpeningSheet> {
  const response = await api.get<OpeningSheet>(`/locations/${locationId}/opening-stock`)
  return response.data
}

export async function saveOpeningStock(
  locationId: number,
  body: { idempotency_key: string; lines: { product_id: number; quantity: number; unit_cost: number; dot: string }[] },
): Promise<OpeningSheet> {
  const response = await api.post<OpeningSheet>(`/locations/${locationId}/opening-stock`, body)
  return response.data
}
