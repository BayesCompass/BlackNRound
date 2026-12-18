export type RoleName = "owner" | "manager" | "counter" | "accounts"

export type SessionCapabilities = {
  analytics_scope: string
  see_cost: boolean
  see_margin: boolean
  see_supplier_bills: boolean
  change_prices: boolean
  give_discount: boolean
  manage_staff: boolean
  manage_business: boolean
  manage_locations: boolean
  manage_suppliers: boolean
  password_change?: boolean
}

export type SessionUser = {
  id: number
  name: string
  mobile: string
  role: RoleName
  all_locations: boolean
  location_ids: number[]
  discount_cap: string
  must_change_password: boolean
  modules: string[]
  actions: string[]
  capabilities: SessionCapabilities
  trade_name?: string
  short_code?: string
  logo?: string | null
}

export type BootstrapStatus = {
  available: boolean
}
