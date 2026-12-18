export type BillingProduct = {
  id: number
  brand_code: string
  brand_name: string
  color?: string
  size: string
  pattern: string
  load_index?: number
  speed_rating?: string
  selling: number | null
  rsp: number | null
  sku?: string | null
  stock: number
  gst_rate: number
  hsn: string
  warranty_years?: number
  invoice?: number | null
}

export type BillingService = {
  name: string
  unit: string
  by_class: boolean
  flat_price: number
  hatch: number
  sedan: number
  muv: number
  suv: number
}

export type BillingBoard = {
  discount_cap: string
  see_cost: boolean
  see_margin: boolean
  home_state: string
  sizes: string[]
  brands: { code: string; name: string; color: string }[]
  products: BillingProduct[]
  services: BillingService[]
  free_rule: { min_tyres: number; follow_up_days: number; services: string[] }
  bill_services?: string[]
}

export type CustomerLookup = {
  id: number
  name: string
  mobile: string | null
  segment: string
  source_customer_id?: string | null
  needs_review?: boolean
  gstin: string
  email: string
  vehicles: { vehicle_no: string; model: string; size: string; odometer: number | null; needs_review?: boolean }[]
  last_bill: {
    date: string
    number: string
    tyre_amount: number
    lines: { quantity: number; brand_name: string; size: string }[]
  } | null
  service_visits: number
  free_services: number
  free_service_value: number
  complaints: number
  complaint_reason: string | null
  complaint_brand: string | null
  wants: string
  usage: string
  vehicle_no?: string
  model?: string
  size?: string
}

export type BillHistoryItem = {
  id: number
  number: string
  date: string
  customer: string
  vehicle: string
  tyres: number | null
  amount: number
  payment: string
  tally: string
  service_only: boolean
}

export type Invoice = {
  id: number
  number: string
  date: string
  customer: string
  phone: string | null
  vehicle: string
  model: string
  customer_gstin: string
  email: string
  email_sent: boolean
  payment_mode: string
  paid_amount: number
  interstate: boolean
  service_only: boolean
  tally: string
  taxable: number
  gst: number
  total: number
  discount_percent: number
  discount_amount: number
  footer_note: string
  free_service_value: number
  tax: { rate: number; taxable: number; gst: number; igst: number; cgst: number; sgst: number }[]
  lines: {
    description: string
    quantity: number
    list_price: number
    price: number
    amount: number
    gst_rate: number
    hsn: string
  }[]
  services: {
    name: string
    quantity: number
    rate: number
    amount: number
    free: boolean
    gst_rate: number
    hsn: string
  }[]
  dealer: {
    trade_name: string
    legal_name: string
    gstin: string
    phone: string
    address: string
    logo: string | null
  }
}
