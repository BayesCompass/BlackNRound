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

export type PurchaseHistory = {
  customer: {
    id: number
    name: string
    mobile: string | null
    segment: string
    gstin: string
    email: string
    vehicles: { vehicle_no: string; model: string; size: string; odometer: number | null }[]
  }
  page: number
  page_size: number
  total: number
  bills: {
    id: number
    number: string
    date: string
    vehicle_no: string
    model: string
    odometer: number | null
    taxable: number
    gst: number
    total: number
    payment_mode: string
    paid_amount: number
    paid_on: string | null
    service_only: boolean
    lines: {
      id: number
      brand_code: string
      brand_name: string
      pattern: string
      size: string
      quantity: number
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
      free_reason?: string
      gst_rate: number
      hsn: string
    }[]
  }[]
}

export type IntelligenceEvidence = {
  invoice_number: string
  bill_date: string
  supports?: string
}

export type CustomerIntelligence = {
  customer: {
    id: number
    name: string
    segment: string
    source_customer_id: string | null
  }
  purchase_summary: {
    bill_count: number
    tyre_bill_count: number
    service_only_bill_count: number
    first_bill_date: string | null
    latest_bill_date: string | null
    tyre_quantity: number
  }
  purchase_frequency: {
    bill_count: number
    span_days: number
  }
  brand_preferences: { brand_code: string; brand_name: string; quantity: number; bill_count: number }[]
  tyre_sizes: { size: string; quantity: number }[]
  patterns: { pattern: string; quantity: number }[]
  repeat_purchases: {
    brand_code: string
    brand_name: string
    pattern: string
    size: string
    quantity: number
    bill_count: number
  }[]
  latest_tyre_purchase: IntelligenceLine | null
  latest_tyre_purchases: IntelligenceLine[]
  vehicles: { vehicle_no: string; model: string | null; size: string | null; odometer: number | null }[]
  service_history: {
    name: string
    service_entries: number
    free_service_entries: number
    paid_service_entries: number
    count_basis: string
  }[]
  size_choice: { size: string | null; source: string; reason: string }
  insights: { id: string; kind: string; text: string; evidence: IntelligenceEvidence[] }[]
  product_recommendations: IntelligenceProduct[]
  unavailable_preferred_products: IntelligenceProduct[]
  service_recommendations: {
    name: string
    charge: string
    category?: string
    basis: string
    reason: string
    evidence: IntelligenceEvidence[]
  }[]
}

export type IntelligenceLine = {
  invoice_number: string
  bill_date: string
  line_id: number
  product_id: number
  brand_code: string
  brand_name: string
  pattern: string
  size: string
  quantity: number
}

export type IntelligenceProduct = {
  product_id: number
  brand_code: string
  brand_name: string
  pattern: string
  size: string
  selling: number | null
  stock: number
  basis?: string
  available?: boolean
  reason: string
  evidence: IntelligenceEvidence[]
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
