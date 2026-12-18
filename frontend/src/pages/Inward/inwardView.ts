import type { DraftLine, InvoiceFilter, InvoiceItem, InvoiceStatus, ProductOption } from "../../types/inward"
import { rupees } from "../Products/productsView"

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

export const NEW_SKU_TOAST = "New products come from the tyre company’s catalogue. Ask the brand rep or Black’N’Round support to add it."
export const FILE_NOTICE = "The file is not read into the form. Enter the supplier invoice below."
export const ADD_SUPPLIER_NOTICE = "Add the supplier under Settings, then return to this invoice."

export function formatDay(iso: string): string {
  const [year, month, day] = iso.split("-").map(Number)
  if (!year || !month || !day) {
    return iso
  }
  return `${day} ${MONTHS[month - 1]} ${year}`
}

export function addDays(iso: string, days: number): string {
  const [year, month, day] = iso.split("-").map(Number)
  const date = new Date(Date.UTC(year, month - 1, day))
  date.setUTCDate(date.getUTCDate() + days)
  const nextMonth = String(date.getUTCMonth() + 1).padStart(2, "0")
  const nextDay = String(date.getUTCDate()).padStart(2, "0")
  return `${date.getUTCFullYear()}-${nextMonth}-${nextDay}`
}

export function invoiceStatus(paid: number, total: number, due: string, today: string): InvoiceStatus {
  if (paid >= total - 1) {
    return "Paid"
  }
  return due < today ? "Overdue" : "Due"
}

export function filterInvoices(invoices: InvoiceItem[], filter: InvoiceFilter): InvoiceItem[] {
  const list = invoices.filter((invoice) => {
    if (filter === "all") {
      return true
    }
    if (filter === "open") {
      return invoice.status !== "Paid"
    }
    return invoice.status === filter
  })
  if (filter === "open" || filter === "Due" || filter === "Overdue") {
    list.sort((left, right) => left.due_date.localeCompare(right.due_date) || left.id - right.id)
  }
  return list.slice(0, 50)
}

export function lineTaxable(quantity: number, rate: number, trade: number): number {
  return quantity * rate * (1 - trade / 100)
}

export function taxRows(parts: { rate: number; taxable: number }[]): { rate: number; taxable: number; gst: number }[] {
  const by = new Map<number, number>()
  for (const part of parts) {
    if (!part.taxable) {
      continue
    }
    by.set(part.rate, (by.get(part.rate) ?? 0) + part.taxable)
  }
  return [...by.keys()]
    .sort((left, right) => right - left)
    .map((rate) => {
      const taxable = by.get(rate) ?? 0
      return { rate, taxable, gst: Math.round(taxable * rate) / 100 }
    })
}

export function lineCheck(product: ProductOption | undefined, rate: number): { label: string; tone: "red" | "amber" | "slate" } {
  if (!product) {
    return { label: "Map to a SKU", tone: "red" }
  }
  if (product.invoice == null) {
    return { label: "No invoice price on the price list", tone: "amber" }
  }
  if (Math.abs(rate - product.invoice) > 1) {
    return { label: `Rate ${rupees(rate)} vs price list ${rupees(product.invoice)}`, tone: "amber" }
  }
  return { label: "OK", tone: "slate" }
}

export function dotProblem(value: string): boolean {
  const text = value.trim().replace(/\s/g, "")
  if (!text) {
    return false
  }
  const match = text.match(/^(\d{1,2})\/?(\d{2})$/)
  if (!match) {
    return true
  }
  const week = Number(match[1])
  return week < 1 || week > 53
}

export function blankLine(locationId: string): DraftLine {
  return {
    key: `${Date.now()}-${Math.random().toString(16).slice(2)}`,
    description: "",
    productId: "",
    quantity: "1",
    rate: "",
    trade: "0",
    dot: "",
    locationId,
    hsn: "",
    gstRate: "",
    match: "",
  }
}

export function interstate(homeGstin: string, supplierGstin: string): boolean {
  const home = homeGstin.trim().slice(0, 2)
  const supplier = supplierGstin.trim().slice(0, 2)
  return /^\d\d$/.test(home) && /^\d\d$/.test(supplier) && home !== supplier
}

export function productsForSupplier(products: ProductOption[], brands: string[]): ProductOption[] {
  if (brands.length === 0) {
    return products
  }
  return products.filter((product) => brands.includes(product.brand_code))
}
