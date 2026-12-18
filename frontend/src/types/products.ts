export type CostPart = { label: string; amount: number }

export type ProductCost = {
  bill: number
  after: number
  true_nlc: number
  on_amount: number
  off_amount: number
  margin_today: number
  true_margin: number
  margin_today_pct: number
  true_margin_pct: number
  discount_pct: number
  on_parts: CostPart[]
  off_parts: CostPart[]
}

export type ProductItem = {
  id: number
  brand_code: string
  brand_name: string
  color: string
  size: string
  pattern: string
  load_index: number
  speed_rating: string
  required_load: number
  required_speed: string
  below: boolean
  gst_code: string
  gst_name: string
  hsn: string
  gst_rate: number
  selling: number | null
  mrp_incl: number | null
  rsp_incl?: number | null
  selling_incl: number | null
  sku?: string | null
  basic_dealer_price?: number | null
  mrp?: number | null
  extra_load?: boolean
  added_by_shop: boolean
  unit_of_measure?: string
  is_active?: boolean
  stock: number
  sold_90: number
  invoice?: number | null
  rsp?: number | null
  incentive?: number
  incentive_on_bill?: boolean
  cost?: ProductCost
}

export type BrandItem = {
  code: string
  name: string
  color: string
  tread: string
  warranty_years: number
  claimed_km: number
  line_name: string
}

export type SizeItem = { label: string; required_load: number; required_speed: string }

export type GstItem = {
  code: string
  name: string
  hsn: string
  rate: number
  effective_from: string
  is_service: boolean
  product_count: number
}

export type GstHistoryItem = {
  name: string
  hsn: string
  rate: number
  effective_from: string
  replaced_on: string
}

export type DiscountItem = {
  id: number
  brand_code: string
  kind: string
  name: string
  mode: string
  value: number
  unit: string
  applies_to: string
  condition: string
  get_count: number
  starts_on: string | null
  ends_on: string | null
}

export type PriceVersionItem = {
  brand_code: string
  version: number
  effective_on: string
  file_name: string
  approved_by: string
  current: boolean
  months_old: number
  old: boolean
}

export type SchemeItem = {
  id: number
  brand_code: string
  brand_name: string
  name: string
  starts_on: string
  ends_on: string
  period: string
  period_kind: "quarter" | "year"
  target_type: string
  target: number
  benefit_type: string
  benefit_value: number
  gift: string
  last_year_achieved: number
  last_year_target: number
  received: number
  achieved: number
  progress: number
  remaining: number
  days_left: number
  closed: boolean
  hit: boolean
  on_pace: number
  if_hit: number
  earned: number
  to_come: number
}

export type ServiceItem = {
  name: string
  unit: string
  by_class: boolean
  flat_price: number
  hatch: number
  sedan: number
  muv: number
  suv: number
}

export type FreeRule = { min_tyres: number; follow_up_days: number; services: string[] }

export type Catalogue = {
  can_change_prices: boolean
  can_edit_gst: boolean
  see_cost: boolean
  see_margin: boolean
  brands: BrandItem[]
  sizes: SizeItem[]
  gst: GstItem[]
  gst_history: GstHistoryItem[]
  products: ProductItem[]
  discounts: DiscountItem[]
  versions: PriceVersionItem[]
  schemes: SchemeItem[]
  services: ServiceItem[]
  free_rule: FreeRule
  running_schemes: number
  price_changes: PriceChange[]
  message?: string
}

export type PriceChange = {
  brand_code: string
  from_version: number
  to_version: number
  effective_on: string
  rows: {
    size: string
    pattern: string
    old_invoice: number | null
    new_invoice: number | null
    change_pct: number
    old_rsp: number | null
    new_rsp: number | null
  }[]
}

export type ProductDraft = {
  brand_code: string
  size: string
  pattern: string
  load_index: string
  speed_rating: string
  gst_code: string
  invoice: string
  rsp: string
  selling: string
}

export type Subtab = "grid" | "pl" | "sch" | "prod" | "gst"
