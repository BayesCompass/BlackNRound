import type { ProductItem } from "../../types/products"

export const SIZE_CHIPS = ["175/65 R14", "185/65 R15", "195/65 R15", "205/55 R16", "215/60 R16"]
export const SPEED_RATINGS = ["Q", "R", "S", "T", "H", "V", "W"]
export const SIZE_GROUPS = ["All SKUs", '16" and above', '15" and above', '14" and below']

export function rupees(value: number): string {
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
    .sort((left, right) => (right.cost?.true_margin ?? right.selling) - (left.cost?.true_margin ?? left.selling))
}

export function fileNotice(): string {
  return "In the live app the list is read into a table for review. This demo shows the last change instead."
}
