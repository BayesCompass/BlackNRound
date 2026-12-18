export type { SessionUser, RoleName } from "./auth"

export type BusinessProfile = {
  trade_name: string
  legal_name: string
  gstin: string
  phone: string
  email: string
  address: string
  logo: string | null
  short_code: string
  home_state: string
  gst_filing: "Monthly" | "Quarterly"
  ca_name: string
  ca_email: string
  message?: string | null
}

export type WorkshopLocation = {
  id: number
  code: string
  name: string
  location_type: "store" | "godown"
  is_active: boolean
  is_main: boolean
  address: string
  distance_km: string | null
  supplies_location_id: number | null
  supplies_name: string | null
  rent: number
  power: number
  staff: number
  other: number
  tyre_count?: number
  stock_value?: number
  lots_recorded?: boolean
  message?: string | null
}

export type Supplier = {
  id: number
  name: string
  gstin: string
  contact: string
  phone: string
  email: string
  credit_days: number
  brands: string[]
  home_state: string
  message?: string | null
}

export type StaffMember = {
  id: number
  name: string
  mobile: string
  email: string | null
  role: import("./auth").SessionUser["role"]
  all_locations: boolean
  location_ids: number[]
  is_active: boolean
  must_change_password: boolean
  temporary_password?: string | null
}

export type BillingRules = {
  bill_prefix: string
  next_bill_number: number
  next_bill_label: string
  bill_footer: string
  owner_percent: string
  manager_percent: string
  counter_percent: string
  message?: string | null
}

export type DiscountLimits = {
  owner_percent: string
  manager_percent: string
  counter_percent: string
  accounts_percent: string
}

export type ActivityItem = {
  id: number
  action: string
  detail: string | null
  created_at: string
  actor_name: string | null
  actor_role: string | null
}
