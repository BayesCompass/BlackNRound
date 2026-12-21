import type { BillingProduct, BillingService } from "../../types/billing"

export const BILL_SERVICES = ["Alignment", "Balancing", "Rotation", "Puncture", "Nitrogen", "Valve", "Alloy repair"]
export const LOST_REASONS = [
  "Price too high",
  "Size out of stock",
  "Brand not stocked",
  "Will come back",
  "Bought elsewhere",
  "Just enquiring",
]
export const DISCOUNT_REASONS = [
  "Regular customer",
  "Fleet / taxi",
  "Match a competitor price",
  "Bulk purchase",
  "Festival offer",
  "Other",
]
export const SEGMENTS = ["Private", "Taxi", "Fleet", "Corporate", "Two-wheeler"]
export const CONDITIONS = ["Worn", "Damaged", "Uneven wear", "Good"]
export const USES = ["City", "Highway", "Taxi / heavy use", "Mixed"]
export const WANTS = ["Long life", "Wet grip", "Comfort", "Low price"]

export type DraftLine = {
  product: BillingProduct
  quantity: number
  price: number
}

export type DraftService = {
  name: string
  charge: boolean | null
}

function money(value: number): number {
  return Math.round(value * 100) / 100
}

export function serviceLabel(name: string): string {
  return name === "Puncture" ? "Puncture repair" : name
}

export function serviceRate(service: BillingService | undefined, tyreQty: number): number {
  if (!service) {
    return 0
  }
  const base = service.by_class ? service.sedan : service.flat_price
  if (service.name === "Balancing" || service.name === "Valve") {
    return base * (tyreQty || 4)
  }
  return base
}

export function workshopToday(now = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(now)
}

function addDays(iso: string, days: number): string {
  const [year, month, day] = iso.split("-").map(Number)
  const next = new Date(Date.UTC(year, (month ?? 1) - 1, (day ?? 1) + days))
  return next.toISOString().slice(0, 10)
}

export function followUpFreeServices(
  bills: {
    id: number
    date: string
    lines: { quantity: number }[]
    services: { name: string; free: boolean; free_reason?: string }[]
  }[],
  rule: { min_tyres: number; follow_up_days?: number; services: string[] },
  today: string,
): string[] {
  const ordered = [...bills].sort((a, b) => b.date.localeCompare(a.date) || b.id - a.id)
  const source = ordered.find((bill) => bill.lines.reduce((sum, line) => sum + line.quantity, 0) >= rule.min_tyres)
  if (!source || rule.follow_up_days == null) return []
  if (today > addDays(source.date, rule.follow_up_days)) return []
  return rule.services.filter(
    (name) =>
      !bills.some(
        (bill) =>
          bill.date > source.date &&
          bill.services.some((service) => service.name === name && service.free && service.free_reason === "With 4 tyres"),
      ),
  )
}

export function previewTotal(input: {
  lines: DraftLine[]
  services: DraftService[]
  catalogue: BillingService[]
  freeRule: { min_tyres: number; services: string[] }
  followUpFree?: string[]
  discountPercent: number
  interstate: boolean
}): {
  tyreQty: number
  list: number
  tyres: number
  serviceRows: { name: string; value: number; free: boolean }[]
  serviceAmount: number
  freeValue: number
  discount: number
  taxable: number
  gst: number
  total: number
  tax: { rate: number; taxable: number; gst: number }[]
} {
  const tyreQty = input.lines.reduce((sum, line) => sum + line.quantity, 0)
  const list = input.lines.reduce((sum, line) => sum + line.quantity * (line.product.selling ?? 0), 0)
  const tyres = input.lines.reduce((sum, line) => sum + line.quantity * line.price, 0)
  const bridgestone = input.lines.some((line) => line.product.brand_code === "BS")
  const serviceRows = input.services.map((item) => {
    const value = serviceRate(
      input.catalogue.find((row) => row.name === item.name),
      tyreQty,
    )
    const free =
      item.charge === false ||
      (item.charge !== true &&
        ((tyreQty >= input.freeRule.min_tyres && input.freeRule.services.includes(item.name)) ||
          (bridgestone && item.name === "Nitrogen") ||
          (tyreQty === 0 && (input.followUpFree ?? []).includes(item.name))))
    return { name: item.name, value, free }
  })
  const serviceAmount = serviceRows.filter((row) => !row.free).reduce((sum, row) => sum + row.value, 0)
  const freeValue = serviceRows.filter((row) => row.free).reduce((sum, row) => sum + row.value, 0)
  const discount = money(((tyres + serviceAmount) * input.discountPercent) / 100)
  const taxable = money(tyres + serviceAmount - discount)
  const byRate = new Map<number, number>()
  for (const line of input.lines) {
    const share = tyres ? (line.quantity * line.price) / tyres : 0
    const part = money(line.quantity * line.price * (1 - input.discountPercent / 100))
    byRate.set(line.product.gst_rate, money((byRate.get(line.product.gst_rate) ?? 0) + part))
    void share
  }
  if (serviceAmount) {
    byRate.set(18, money((byRate.get(18) ?? 0) + serviceAmount * (1 - input.discountPercent / 100)))
  }
  const tax = [...byRate.entries()]
    .filter(([, taxablePart]) => taxablePart)
    .sort((a, b) => b[0] - a[0])
    .map(([rate, taxablePart]) => ({
      rate,
      taxable: taxablePart,
      gst: money((taxablePart * rate) / 100),
    }))
  const gst = money(tax.reduce((sum, row) => sum + row.gst, 0))
  return {
    tyreQty,
    list,
    tyres,
    serviceRows,
    serviceAmount,
    freeValue,
    discount,
    taxable,
    gst,
    total: money(taxable + gst),
    tax,
  }
}

export function rupees(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) {
    return "—"
  }
  const rounded = Math.round(Math.abs(value)).toLocaleString("en-IN")
  return `${value < 0 ? "−₹" : "₹"}${rounded}`
}

export function shortDate(iso: string): string {
  const [year, month, day] = iso.split("-").map(Number)
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
  return `${day} ${months[(month ?? 1) - 1]} ${year}`
}
