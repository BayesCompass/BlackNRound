export type InvoiceStatus = "Paid" | "Overdue" | "Due"
export type InvoiceFilter = "open" | "Overdue" | "Due" | "Paid" | "all"
export type InwardTab = "inv" | "cn" | "new" | "orders"

export type InvoiceItem = {
  id: number
  supplier_id: number
  supplier_name: string
  brand_code: string
  brand_name: string
  brand_color: string
  invoice_number: string
  invoice_date: string
  due_date: string
  location_name: string
  quantity: number
  taxable: number
  gst: number
  total: number
  paid: number
  balance: number
  paid_on: string | null
  status: InvoiceStatus
  cash_discount_percent: number
  interstate: boolean
  prompt_save: number
  purchase_order_id?: number | null
  purchase_order_number?: string | null
}

export type Kpis = {
  open_balance: number
  open_count: number
  overdue_balance: number
  overdue_count: number
  due_soon_balance: number
  due_soon_count: number
  cash_discount: number
  cash_discount_count: number
}

export type CreditNoteItem = {
  id: number
  supplier_name: string
  brand_name: string
  reference: string
  reason: string
  against: string
  taxable: number
  gst: number
  amount: number
  adjustment: string
  note_date: string
}

export type ExpectedNote = {
  supplier_id: number | null
  supplier_name: string
  brand_code: string
  brand_name: string
  reason: string
  detail: string
  amount: number
  expected_by: string
  late_days: number
  scheme_id: number | null
  invoice_id: number | null
}

export type SupplierOption = {
  id: number
  name: string
  gstin: string
  credit_days: number
  brands: string[]
}

export type LocationOption = {
  id: number
  name: string
  location_type: string
}

export type ProductOption = {
  id: number
  brand_code: string
  brand_name: string
  size: string
  pattern: string
  invoice: number | null
  trade_percent: number
  gst_rate: number
  hsn?: string
}

export type ReasonGroup = {
  group: string
  items: { name: string; with_gst: boolean }[]
}

export type InwardBoard = {
  invoices: InvoiceItem[]
  kpis: Kpis
  credit_notes: CreditNoteItem[]
  expected: ExpectedNote[]
  expected_late: number
  kept_on_account: number
  suppliers: SupplierOption[]
  locations: LocationOption[]
  products: ProductOption[]
  reasons: ReasonGroup[]
  expense_heads: string[]
  home_gstin: string
  message?: string | null
}

export type DraftLine = {
  key: string
  description: string
  productId: string
  quantity: string
  rate: string
  trade: string
  dot: string
  locationId: string
  purchaseOrderLineId?: string
  hsn?: string
  gstRate?: string
  match?: string
}
