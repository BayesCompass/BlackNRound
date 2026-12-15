export type BuyAheadSizeRequest = {
  size: string
  pattern: string
  sold_90: number
  stock: number
  purchase_cost: number
}

export type BuyAheadRequest = {
  brand: string
  price_change_percent: number
  effective_on: string
  holding_cost_percent: number
  cash_in_hand: number
  bank_balance: number
  weeks?: number
  sizes?: BuyAheadSizeRequest[]
}

export type BuyAheadSizeResult = {
  size: string
  pattern: string
  monthly_pace: number
  expected_stock: number
  quantity: number
  saving: number
  holding_cost: number
  credit: number
  weeks_stock_now: number
  weeks_covered_after: number
}

export type BuyAheadResponse = {
  order_possible: boolean
  excluded_count: number
  brand: string
  effective_on: string
  price_change_percent: number
  sizes: BuyAheadSizeResult[]
  message?: string
  recommended_week?: number
  week?: number
  quantity?: number
  saving?: number
  holding_cost?: number
  net_saving?: number
  money_needed?: number
  cash_left?: number
  credit?: number
  credit_claimable?: boolean
  weekly_net_savings?: number[]
}
