export type AnalyticsTab = "profit" | "sales" | "customers" | "stock" | "service"

export type AnalyticsPeriod = {
  key: string
  label: string
  start: string
  end: string
  days: number
}

export type AnalyticsBoard = {
  tab: AnalyticsTab
  period: AnalyticsPeriod
  see_cost: boolean
  scope: string
  filters: { brand: string; size: string; weekday: string }
  brands: { code: string; name: string }[]
  sizes: string[]
  empty: boolean
  profit?: ProfitView
  sales?: SalesView
  customers?: CustomersView
  complaints?: { count: number; open: number; resolved: number }
  stock?: StockView
  service?: ServiceView
}

export type ProfitView = {
  lead: string
  months: {
    month: string
    partial: boolean
    units: number
    sales: number
    bill_margin?: number
    after?: number
    schemes?: number
    free_service?: number
    true_margin?: number
    margin_pct?: number
  }[]
  brands: {
    brand_code: string
    brand_name: string
    units: number
    sales: number
    bill_margin?: number
    after?: number
    schemes?: number
    free_service?: number
    true_margin?: number
    margin_pct?: number
    stock_value?: number
    turns?: number
    return_on_stock?: number
    complaints: number
    vs_ly_pts?: number | null
  }[]
  sizes: {
    size: string
    units: number
    sales: number
    margin?: number
    margin_pct?: number
    per_tyre?: number
    share?: number
  }[]
  schemes: { id: number; brand_name: string; name: string; achieved: number; target: number; accrued: number; hit: boolean }[]
  points: {
    brand: MarginPoint[]
    size: MarginPoint[]
    sku: MarginPoint[]
  }
  totals: { units: number; sales: number; true_margin: number | null }
}

export type MarginPoint = {
  label: string
  brand_code: string | null
  margin: number
  turns: number
  sales: number
}

export type SalesView = {
  tyres: number
  tyre_sales: number
  bills: number
  gst: number
  collected: number
  average_price: number
  true_margin?: number | null
  margin_pct?: number | null
  weekdays: { day: string; tyres: number }[]
  lost: { reason: string; count: number; quantity: number; value: number }[]
  by_size: { size: string; tyres: number; sales: number; share: number; margin_pct: number | null; stock: number }[]
  by_brand: { brand_code: string; brand_name: string; tyres: number; sales: number; share: number; margin_pct: number | null; stock: number }[]
  months: { label: string; tyres: number; sales: number; margin_pct: number | null; avg_price: number | null; partial: boolean }[]
  quarters: { label: string; tyres: number; sales: number; margin_pct: number | null; avg_price: number | null }[]
}

export type CustomersView = {
  customers: number
  bills: number
  new: number
  returning: number
  returning_share: number
  returning_sales: number
  sales: number
  months: { label: string; new: number; returning: number }[]
  segments: { segment: string; customers: number; sales: number; share: number; avg_spend: number; returned: number }[]
  mix: { label: string; customers: number; spend: number; avg_spend: number; visits: number; avg_bill: number; tyres: number | null }[]
  avg_spend: number
  avg_tyre_bill: number
  avg_service_bill: number
  visits: number
  bands: { label: string; customers: number }[]
  to_call: {
    call_key: string
    type: string
    name: string
    phone: string | null
    vehicle: string
    size: string
    why: string
    visits: number
    last_visit: string
    outcome: string | null
  }[]
}

export type StockView = {
  tyres: number
  bought: number
  sold: number
  opening_in_stock: number
  ageing: number
  locations: { id: number; name: string }[]
  skus: {
    product_id: number
    brand_code: string
    brand_name: string
    size: string
    pattern: string
    locations: { id: number; name: string; quantity: number }[]
    total: number
    oldest_dot: string
    age_days: number
    sold_90: number
    cover_days: number | null
    status: string
    value?: number
  }[]
  brands: {
    brand_code: string
    brand_name: string
    tyres: number
    value: number
    cover_days: number | null
    turns: number
    gmroi: number
    aged_value: number
    bought_minus_sold: number
  }[]
  by_rim: StockGroup[]
  by_size: StockGroup[]
  lost_no_stock_qty: number
  lost_no_stock_customers: number
  stock_value?: number
  gmroi?: number
  turns?: number
  cover_days?: number | null
  aged_value?: number
  aged_share?: number
  lost_no_stock_value?: number
  hold_cost?: number
  hold_per_tyre?: number | null
  orders: {
    purchase_placed: number
    purchase_received: number
    purchase_outstanding: number
    customer_placed: number
    customer_fulfilled: number
  }
}

export type StockGroup = {
  label: string
  tyres: number
  sold: number
  lost_qty: number
  cover_days: number | null
  value?: number
  lost_value?: number
}

export type ServiceView = {
  revenue: number
  prior_revenue: number | null
  paid_jobs: number
  paid_value: number
  free_jobs: number
  free_value: number
  four_tyre_bills: number
  four_tyre_free: number
  jobs: number
  by_reason: { reason: string; jobs: number; value: number }[]
  by_brand: { brand_code: string; brand_name: string; value: number }[]
  by_service: { service: string; charged: number; free: number }[]
}
