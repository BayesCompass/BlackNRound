import type { BuyAheadRequest, BuyAheadResponse, BuyAheadSizeRequest, BuyAheadSizeResult } from "../../types/buyAhead"

export type SizeDraft = {
  id: string
  size: string
  pattern: string
  sold_90: string
  stock: string
  purchase_cost: string
}

export type BuyAheadDraft = {
  brand: string
  price_change_percent: string
  effective_on: string
  holding_cost_percent: string
  cash_in_hand: string
  bank_balance: string
  sizes: SizeDraft[]
}

export type BuyIssue = {
  key: string
  kind: "blank" | "invalid"
  label: string
  message: string
}

const numberPattern = /^-?(?:\d+\.?\d*|\.\d+)$/
const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

let nextSizeId = 1

export function emptyBuyAheadDraft(): BuyAheadDraft {
  return {
    brand: "",
    price_change_percent: "",
    effective_on: "",
    holding_cost_percent: "",
    cash_in_hand: "",
    bank_balance: "",
    sizes: [],
  }
}

export function emptySizeRow(): SizeDraft {
  nextSizeId += 1
  return { id: `size-${nextSizeId}`, size: "", pattern: "", sold_90: "", stock: "", purchase_cost: "" }
}

export function workshopToday(now = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(now)
}

export function seedMoney(value: string): string | null {
  const parsed = readNumber(value)
  if (parsed.state === "value" && parsed.value >= 0) {
    return value.trim()
  }
  return null
}

export function buyAheadIssues(draft: BuyAheadDraft, today: string): BuyIssue[] {
  const issues: BuyIssue[] = []
  const brand = draft.brand.trim()
  if (brand === "") {
    issues.push(blank("brand", "Brand"))
  } else if (brand.length > 80) {
    issues.push(invalid("brand", "Brand", "Brand must be 1 to 80 characters."))
  }

  const price = readNumber(draft.price_change_percent)
  if (price.state === "empty") {
    issues.push(blank("price_change_percent", "Price change (%)"))
  } else if (price.state === "invalid") {
    issues.push(invalid("price_change_percent", "Price change (%)", "Price change needs a number."))
  }

  const date = draft.effective_on.trim()
  if (date === "") {
    issues.push(blank("effective_on", "From"))
  } else if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || date <= today) {
    issues.push(invalid("effective_on", "From", "Pick a date after today."))
  }

  const holding = readNumber(draft.holding_cost_percent)
  if (holding.state === "empty") {
    issues.push(blank("holding_cost_percent", "Holding cost a month (%)"))
  } else if (holding.state === "invalid" || holding.value < 0.5) {
    issues.push(invalid("holding_cost_percent", "Holding cost a month (%)", "Holding cost is at least 0.5% a month."))
  }

  pushMoney(issues, "cash_in_hand", "Cash in hand (₹)", draft.cash_in_hand)
  pushMoney(issues, "bank_balance", "Bank balance (₹)", draft.bank_balance)

  draft.sizes.forEach((row, index) => {
    if (!rowStarted(row)) {
      return
    }
    const name = `Size ${index + 1}`
    const size = row.size.trim()
    if (size === "") {
      issues.push(blank(`${row.id}-size`, `${name} size`))
    } else if (size.length > 40) {
      issues.push(invalid(`${row.id}-size`, `${name} size`, `${name} size must be 1 to 40 characters.`))
    }
    if (row.pattern.trim().length > 40) {
      issues.push(invalid(`${row.id}-pattern`, `${name} pattern`, `${name} pattern must be at most 40 characters.`))
    }
    const sold = readInteger(row.sold_90)
    if (sold.state === "empty") {
      issues.push(blank(`${row.id}-sold`, `${name} sold in 90 days`))
    } else if (sold.state === "invalid" || sold.value < 0) {
      issues.push(invalid(`${row.id}-sold`, `${name} sold in 90 days`, `${name} sold in 90 days needs a whole number that is at least zero.`))
    }
    pushRowMoney(issues, row.id, name, "stock", "stock now", row.stock)
    pushRowMoney(issues, row.id, name, "cost", "purchase cost", row.purchase_cost)
  })
  return issues
}

export function buyAheadPayload(draft: BuyAheadDraft, chosenWeek: number | null, today: string): BuyAheadRequest | null {
  if (buyAheadIssues(draft, today).length > 0) {
    return null
  }
  const price = readNumber(draft.price_change_percent)
  const holding = readNumber(draft.holding_cost_percent)
  const cash = readNumber(draft.cash_in_hand)
  const bank = readNumber(draft.bank_balance)
  if (price.state !== "value" || holding.state !== "value" || cash.state !== "value" || bank.state !== "value") {
    return null
  }
  const sizes: BuyAheadSizeRequest[] = []
  for (const row of draft.sizes.filter(rowStarted)) {
    const sold = readInteger(row.sold_90)
    const stock = readNumber(row.stock)
    const cost = readNumber(row.purchase_cost)
    if (sold.state !== "value" || stock.state !== "value" || cost.state !== "value") {
      return null
    }
    sizes.push({
      size: row.size.trim(),
      pattern: row.pattern.trim(),
      sold_90: sold.value,
      stock: stock.value,
      purchase_cost: cost.value,
    })
  }
  const body: BuyAheadRequest = {
    brand: draft.brand.trim(),
    price_change_percent: price.value,
    effective_on: draft.effective_on.trim(),
    holding_cost_percent: holding.value,
    cash_in_hand: cash.value,
    bank_balance: bank.value,
    sizes,
  }
  if (chosenWeek != null) {
    body.weeks = chosenWeek
  }
  return body
}

export function orderMessage(response: BuyAheadResponse): string | null {
  if (!response.order_possible || response.price_change_percent <= 0 || response.quantity == null) {
    return null
  }
  const lines = response.sizes.filter((size) => size.quantity > 0)
  if (lines.length === 0) {
    return null
  }
  const detail = lines
    .map((size) => {
      const pattern = size.pattern.trim()
      return `${response.brand} ${size.size}${pattern ? ` ${pattern}` : ""} × ${size.quantity}`
    })
    .join("\n")
  return `${response.brand}\n${detail}\nTotal ${response.quantity} tyres. Please deliver before ${formatWorkshopDate(response.effective_on)}.`
}

export function visibleSizes(response: BuyAheadResponse): BuyAheadSizeResult[] {
  if (response.price_change_percent > 0) {
    return response.sizes.filter((size) => size.quantity > 0)
  }
  if (response.price_change_percent < 0) {
    return response.sizes.filter((size) => size.credit > 0)
  }
  return []
}

export function stockTextForResponse(draft: BuyAheadDraft, response: BuyAheadResponse): string[] {
  const kept = draft.sizes.filter((row) => {
    if (!rowStarted(row)) {
      return false
    }
    const sold = readInteger(row.sold_90)
    return sold.state === "value" && sold.value >= 3
  })
  return response.sizes.map((_, index) => kept[index]?.stock.trim() ?? "")
}

export function formatWorkshopDate(iso: string): string {
  const [year, month, day] = iso.split("-")
  const monthName = months[Number(month) - 1] ?? month
  return `${Number(day)} ${monthName} ${year}`
}

function blank(key: string, label: string): BuyIssue {
  return { key, kind: "blank", label, message: `${label} is still needed.` }
}

function invalid(key: string, label: string, message: string): BuyIssue {
  return { key, kind: "invalid", label, message }
}

function pushMoney(issues: BuyIssue[], key: string, label: string, raw: string) {
  const parsed = readNumber(raw)
  if (parsed.state === "empty") {
    issues.push(blank(key, label))
  } else if (parsed.state === "invalid" || parsed.value < 0) {
    issues.push(invalid(key, label, `${label} needs a number that is at least zero.`))
  }
}

function pushRowMoney(issues: BuyIssue[], id: string, name: string, key: string, label: string, raw: string) {
  const parsed = readNumber(raw)
  if (parsed.state === "empty") {
    issues.push(blank(`${id}-${key}`, `${name} ${label}`))
  } else if (parsed.state === "invalid" || parsed.value < 0) {
    issues.push(invalid(`${id}-${key}`, `${name} ${label}`, `${name} ${label} needs a number that is at least zero.`))
  }
}

function rowStarted(row: SizeDraft): boolean {
  return [row.size, row.pattern, row.sold_90, row.stock, row.purchase_cost].some((value) => value.trim() !== "")
}

type Read = { state: "empty" } | { state: "invalid" } | { state: "value"; value: number }

function readNumber(raw: string): Read {
  const text = raw.trim()
  if (text === "") {
    return { state: "empty" }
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

function readInteger(raw: string): Read {
  const text = raw.trim()
  if (text.includes(".")) {
    return { state: "invalid" }
  }
  const parsed = readNumber(text)
  if (parsed.state !== "value" || !Number.isInteger(parsed.value)) {
    return parsed.state === "value" ? { state: "invalid" } : parsed
  }
  return parsed
}
