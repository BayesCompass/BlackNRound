import type { ProductItem } from "../../types/products"

export const SIZE_CHIPS = ["175/65 R14", "185/65 R15", "195/65 R15", "205/55 R16", "215/60 R16"]
export const SPEED_RATINGS = ["Q", "R", "S", "T", "H", "V", "W"]
export const SIZE_GROUPS = ["All SKUs", '16" and above', '15" and above', '14" and below']

export function rupees(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) {
    return "—"
  }
  const rounded = Math.round(Math.abs(value)).toLocaleString("en-IN")
  return `${value < 0 ? "−₹" : "₹"}${rounded}`
}

export function percent(value: number, digits = 1): string {
  return `${(value * 100).toFixed(digits)}%`
}

export function heat(value: number, low: number, high: number): string {
  const span = high - low || 1
  const fraction = Math.max(0, Math.min(1, (value - low) / span))
  return `color-mix(in srgb, var(--accent) ${Math.round(8 + fraction * 62)}%, var(--surface))`
}

export function productsInSize(products: ProductItem[], size: string): ProductItem[] {
  return products
    .filter((product) => product.size === size)
    .slice()
    .sort((left, right) => (right.cost?.true_margin ?? right.selling ?? 0) - (left.cost?.true_margin ?? left.selling ?? 0))
}

export function fileNotice(): string {
  return "Prices are edited in the table. A CSV with Size, Pattern, Invoice, RSP and Selling price can be checked here, then saved as the next version."
}

export type PriceListDraft = {
  size: string
  pattern: string
  invoice: number | null
  rsp: number | null
  selling: number | null
}

export function readPriceCsv(text: string): { rows: PriceListDraft[]; error: string | null } {
  const lines = text.split(/\r?\n/).map((line) => line.trim()).filter(Boolean)
  if (lines.length < 2) {
    return { rows: [], error: "The CSV needs a header and at least one price row." }
  }
  const header = lines[0].split(",").map((cell) => cell.trim().toLowerCase())
  const index = (name: string) => header.indexOf(name)
  const sizeAt = index("size")
  const patternAt = index("pattern")
  const invoiceAt = index("invoice")
  const rspAt = index("rsp")
  const sellingAt = header.findIndex((cell) => cell === "selling" || cell === "selling price")
  if ([sizeAt, patternAt, invoiceAt, rspAt, sellingAt].some((value) => value < 0)) {
    return { rows: [], error: "The CSV needs Size, Pattern, Invoice, RSP and Selling price." }
  }
  const rows: PriceListDraft[] = []
  for (const line of lines.slice(1)) {
    const cells = line.split(",").map((cell) => cell.trim())
    const invoice = optionalCsvPrice(cells[invoiceAt])
    const rsp = optionalCsvPrice(cells[rspAt])
    const selling = optionalCsvPrice(cells[sellingAt])
    if (!cells[sizeAt] || !cells[patternAt] || invoice === undefined || rsp === undefined || selling === undefined) {
      return { rows: [], error: "Check every row. Each needs Size and Pattern. Invoice, RSP and Selling price may be blank, or a price above 0." }
    }
    rows.push({ size: cells[sizeAt], pattern: cells[patternAt], invoice, rsp, selling })
  }
  return { rows, error: null }
}

function optionalCsvPrice(value: string | undefined): number | null | undefined {
  if (value == null || value === "") return null
  const amount = Number(value)
  if (!Number.isFinite(amount) || amount <= 0) return undefined
  return amount
}
