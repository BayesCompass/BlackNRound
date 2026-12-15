import type { ForecastRequest } from "../../types/simulation"

export const swingDefaults = {
  tyres_sold_swing: 12,
  tyres_bought_swing: 10,
  vehicles_serviced_swing: 15,
  stock_quantity_swing: 10,
  selling_price_swing: 4,
  purchase_cost_swing: 3,
  margin_swing: 1.5,
} as const

export type SwingKey = keyof typeof swingDefaults

export type LevelKey =
  | "tyres_sold"
  | "tyres_bought"
  | "vehicles_serviced"
  | "stock_quantity"
  | "selling_price"
  | "purchase_cost"
  | "margin_percent"
  | "service_charge"

export type MoneyKey =
  | "cash_in_hand"
  | "bank_balance"
  | "fixed_expenses"
  | "customer_balance"
  | "credit_outstanding"
  | "supplier_balance"
  | "supplier_days"
  | "holding_cost_percent"

export type HorizonChoice = "" | "1" | "3" | "6" | "12"

export type ForecastDraft = {
  levels: Record<LevelKey, string>
  swings: Record<SwingKey, number>
  money: Record<MoneyKey, string>
  horizon: HorizonChoice
  fixedSource: "entered" | "setup"
}

type Rule = "quantity" | "money" | "margin" | "days" | "holding"

export const levelFields: { key: LevelKey; label: string; group: "Quantities" | "Values"; rule: Rule }[] = [
  { key: "tyres_sold", label: "Tyres sold", group: "Quantities", rule: "quantity" },
  { key: "tyres_bought", label: "Tyres bought", group: "Quantities", rule: "quantity" },
  { key: "vehicles_serviced", label: "Vehicles serviced", group: "Quantities", rule: "quantity" },
  { key: "stock_quantity", label: "Average stock held (tyres)", group: "Quantities", rule: "quantity" },
  { key: "selling_price", label: "Average selling price per tyre", group: "Values", rule: "money" },
  { key: "purchase_cost", label: "Average purchase cost per tyre", group: "Values", rule: "money" },
  { key: "margin_percent", label: "True margin", group: "Values", rule: "margin" },
  { key: "service_charge", label: "Service charge per vehicle", group: "Values", rule: "money" },
]

export const swingForLevel: Partial<Record<LevelKey, SwingKey>> = {
  tyres_sold: "tyres_sold_swing",
  tyres_bought: "tyres_bought_swing",
  vehicles_serviced: "vehicles_serviced_swing",
  stock_quantity: "stock_quantity_swing",
  selling_price: "selling_price_swing",
  purchase_cost: "purchase_cost_swing",
  margin_percent: "margin_swing",
}

export const swingFields: { key: SwingKey; label: string; min: number; max: number; step: number; unit: "%" | "points" }[] = [
  { key: "tyres_sold_swing", label: "Tyres sold can swing", min: 0, max: 40, step: 1, unit: "%" },
  { key: "tyres_bought_swing", label: "Tyres bought can swing", min: 0, max: 40, step: 1, unit: "%" },
  { key: "vehicles_serviced_swing", label: "Vehicles serviced can swing", min: 0, max: 40, step: 1, unit: "%" },
  { key: "stock_quantity_swing", label: "Average stock held can swing", min: 0, max: 40, step: 1, unit: "%" },
  { key: "selling_price_swing", label: "Average selling price can swing", min: 0, max: 40, step: 1, unit: "%" },
  { key: "purchase_cost_swing", label: "Average purchase cost can swing", min: 0, max: 40, step: 1, unit: "%" },
  { key: "margin_swing", label: "True margin can swing", min: 0, max: 5, step: 0.5, unit: "points" },
]

export const horizons: { value: Exclude<HorizonChoice, "">; label: string }[] = [
  { value: "1", label: "Monthly" },
  { value: "3", label: "3 months" },
  { value: "6", label: "6 months" },
  { value: "12", label: "1 year" },
]

export type FieldIssue = {
  key: string
  label: string
  message: string
  kind: "blank" | "invalid"
}

export type ExpenseLine = {
  name: string
  is_optional: boolean
  is_active: boolean
  amount: string | null
}

export type ExpenseSuggestion = { ready: true; total: string } | { ready: false; missing: string[] }

const numberPattern = /^-?(?:\d+\.?\d*|\.\d+)$/

export function emptyDraft(): ForecastDraft {
  return {
    levels: {
      tyres_sold: "",
      tyres_bought: "",
      vehicles_serviced: "",
      stock_quantity: "",
      selling_price: "",
      purchase_cost: "",
      margin_percent: "",
      service_charge: "",
    },
    swings: { ...swingDefaults },
    money: {
      cash_in_hand: "",
      bank_balance: "",
      fixed_expenses: "",
      customer_balance: "",
      credit_outstanding: "",
      supplier_balance: "",
      supplier_days: "",
      holding_cost_percent: "",
    },
    horizon: "",
    fixedSource: "entered",
  }
}

export function swingReadout(value: number, unit: "%" | "points"): string {
  return unit === "points" ? `±${value} points` : `±${value}%`
}

export function shortRupee(value: number): string {
  const absolute = Math.abs(value)
  const sign = value < 0 ? "−₹" : "₹"
  if (absolute >= 1e7) {
    return `${sign}${(absolute / 1e7).toFixed(2)} Cr`
  }
  if (absolute >= 1e5) {
    return `${sign}${(absolute / 1e5).toFixed(1)} L`
  }
  if (absolute >= 1e3) {
    return `${sign}${(absolute / 1e3).toFixed(1)}k`
  }
  return `${sign}${Math.round(absolute)}`
}

export function groupedRupees(plain: string): string {
  const negative = plain.startsWith("-")
  const [whole, fraction] = plain.replace("-", "").split(".")
  const grouped = Number(whole).toLocaleString("en-IN")
  const body = fraction ? `${grouped}.${fraction}` : grouped
  return `${negative ? "−" : ""}₹${body}`
}

export function openingCash(cash: string, bank: string): number | null {
  const drawer = readNumber(cash)
  const account = readNumber(bank)
  if (drawer.state !== "value" || account.state !== "value" || drawer.value < 0 || account.value < 0) {
    return null
  }
  return drawer.value + account.value
}

export function requiredExpenseTotal(expenses: ExpenseLine[]): ExpenseSuggestion {
  const required = expenses.filter((expense) => expense.is_active && !expense.is_optional)
  const missing = required.filter((expense) => amountToPaise(expense.amount) == null).map((expense) => expense.name)
  if (required.length === 0 || missing.length > 0) {
    return { ready: false, missing }
  }
  const paise = required.reduce((sum, expense) => sum + (amountToPaise(expense.amount) ?? 0), 0)
  const rupees = Math.trunc(paise / 100)
  const fraction = Math.abs(paise % 100)
  const total = fraction === 0 ? String(rupees) : `${rupees}.${String(fraction).padStart(2, "0")}`
  return { ready: true, total }
}

export function fieldIssues(draft: ForecastDraft): FieldIssue[] {
  const issues: FieldIssue[] = []
  for (const field of levelFields) {
    issues.push(...checkField(field.key, field.label, draft.levels[field.key], field.rule))
  }
  for (const field of swingFields) {
    const value = draft.swings[field.key]
    if (value < field.min || value > field.max) {
      issues.push({
        key: field.key,
        label: field.label,
        kind: "invalid",
        message: `${field.label} must stay from ${field.min} to ${field.max}.`,
      })
    }
  }
  issues.push(
    ...checkField("cash_in_hand", "Cash in hand", draft.money.cash_in_hand, "money"),
    ...checkField("bank_balance", "Bank balance", draft.money.bank_balance, "money"),
    ...checkField("fixed_expenses", "Fixed expenses a month", draft.money.fixed_expenses, "money"),
    ...checkField("customer_balance", "Opening customer balance (ex-GST)", draft.money.customer_balance, "money"),
    ...checkField("credit_outstanding", "Average credit outstanding (ex-GST)", draft.money.credit_outstanding, "money"),
    ...checkField("supplier_balance", "Opening supplier balance (ex-GST)", draft.money.supplier_balance, "money"),
    ...checkField("supplier_days", "We pay suppliers in", draft.money.supplier_days, "days"),
    ...checkField("holding_cost_percent", "Cost of holding stock", draft.money.holding_cost_percent, "holding"),
  )
  if (draft.horizon === "") {
    issues.push({
      key: "horizon_months",
      label: "Forecast horizon",
      kind: "blank",
      message: "Choose a forecast horizon.",
    })
  }
  return issues
}

export function forecastPayload(draft: ForecastDraft): ForecastRequest | null {
  if (fieldIssues(draft).length > 0 || draft.horizon === "") {
    return null
  }
  return {
    tyres_sold: numberValue(draft.levels.tyres_sold),
    tyres_bought: numberValue(draft.levels.tyres_bought),
    vehicles_serviced: numberValue(draft.levels.vehicles_serviced),
    stock_quantity: numberValue(draft.levels.stock_quantity),
    selling_price: numberValue(draft.levels.selling_price),
    purchase_cost: numberValue(draft.levels.purchase_cost),
    margin_percent: numberValue(draft.levels.margin_percent),
    service_charge: numberValue(draft.levels.service_charge),
    tyres_sold_swing: draft.swings.tyres_sold_swing,
    tyres_bought_swing: draft.swings.tyres_bought_swing,
    vehicles_serviced_swing: draft.swings.vehicles_serviced_swing,
    stock_quantity_swing: draft.swings.stock_quantity_swing,
    selling_price_swing: draft.swings.selling_price_swing,
    purchase_cost_swing: draft.swings.purchase_cost_swing,
    margin_swing: draft.swings.margin_swing,
    cash_in_hand: numberValue(draft.money.cash_in_hand),
    bank_balance: numberValue(draft.money.bank_balance),
    fixed_expenses: numberValue(draft.money.fixed_expenses),
    customer_balance: numberValue(draft.money.customer_balance),
    credit_outstanding: numberValue(draft.money.credit_outstanding),
    supplier_balance: numberValue(draft.money.supplier_balance),
    supplier_days: numberValue(draft.money.supplier_days),
    holding_cost_percent: numberValue(draft.money.holding_cost_percent),
    horizon_months: Number(draft.horizon) as ForecastRequest["horizon_months"],
  }
}

export function horizonPhrase(months: number): string {
  if (months === 1) {
    return "this month"
  }
  const match = horizons.find((item) => Number(item.value) === months)
  return `in the next ${match?.label ?? `${months} months`}`
}

function checkField(key: string, label: string, raw: string, rule: Rule): FieldIssue[] {
  const parsed = readNumber(raw)
  if (parsed.state === "blank") {
    return [{ key, label, kind: "blank", message: `Enter ${label.charAt(0).toLowerCase()}${label.slice(1)}.` }]
  }
  if (parsed.state === "invalid") {
    return [{ key, label, kind: "invalid", message: `${label} must be a number.` }]
  }
  if (rule === "margin" && (parsed.value < -20 || parsed.value > 60)) {
    return [{ key, label, kind: "invalid", message: "True margin must be from −20 to 60." }]
  }
  if ((rule === "quantity" || rule === "money") && parsed.value < 0) {
    return [{ key, label, kind: "invalid", message: `${label} must be zero or more.` }]
  }
  if (rule === "days" && (!Number.isInteger(parsed.value) || parsed.value < 0 || parsed.value > 90)) {
    return [{ key, label, kind: "invalid", message: "We pay suppliers in must be a whole number from 0 to 90." }]
  }
  if (rule === "holding" && (parsed.value < 0 || parsed.value > 30)) {
    return [{ key, label, kind: "invalid", message: "Cost of holding stock must be from 0 to 30 percent a year." }]
  }
  return []
}

function numberValue(raw: string): number {
  const parsed = readNumber(raw)
  return parsed.state === "value" ? parsed.value : 0
}

function readNumber(raw: string): { state: "blank" } | { state: "invalid" } | { state: "value"; value: number } {
  const text = raw.trim()
  if (text === "") {
    return { state: "blank" }
  }
  if (!numberPattern.test(text)) {
    return { state: "invalid" }
  }
  const value = Number(text)
  if (!Number.isFinite(value)) {
    return { state: "invalid" }
  }
  return { state: "value", value }
}

function amountToPaise(amount: string | null): number | null {
  if (amount == null) {
    return null
  }
  const text = amount.trim()
  if (!/^\d+(\.\d{1,2})?$/.test(text)) {
    return null
  }
  const [whole, fraction = ""] = text.split(".")
  return Number(whole) * 100 + Number(fraction.padEnd(2, "0"))
}
