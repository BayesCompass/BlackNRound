export type Band = {
  low: number
  likely: number
  high: number
}

export type ForecastMonth = {
  name: string
  sales: Band
  profit: Band
  money_in: Band
  paid_to_suppliers: Band
  fixed_expenses: number
  closing_cash: Band
}

export type ForecastTotals = {
  sales: number
  profit: number
  money_in: number
  paid_to_suppliers: number
  fixed_expenses: number
}

export type ForecastResponse = {
  sales: Band
  profit: Band
  lowest_cash: Band
  shortfall_probability: number
  season_source: "flat" | "supplied"
  months: ForecastMonth[]
  totals: ForecastTotals
}

export type ForecastRequest = {
  tyres_sold: number
  tyres_bought: number
  vehicles_serviced: number
  stock_quantity: number
  selling_price: number
  purchase_cost: number
  margin_percent: number
  service_charge: number
  tyres_sold_swing: number
  tyres_bought_swing: number
  vehicles_serviced_swing: number
  stock_quantity_swing: number
  selling_price_swing: number
  purchase_cost_swing: number
  margin_swing: number
  cash_in_hand: number
  bank_balance: number
  fixed_expenses: number
  customer_balance: number
  credit_outstanding: number
  supplier_balance: number
  supplier_days: number
  holding_cost_percent: number
  horizon_months: 1 | 3 | 6 | 12
}
