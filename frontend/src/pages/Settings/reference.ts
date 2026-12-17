export const GSTIN_RE = /^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/
export const EMAIL_RE = /^.+@.+\..+$/
export const LOGIN_MOBILE_RE = /^[6-9]\d{9}$/

export function loginDigits(value: string): string {
  return value.replace(/\D/g, "")
}

export function validLoginMobile(value: string): boolean {
  return LOGIN_MOBILE_RE.test(loginDigits(value))
}

/** A typed credit period. Empty, negative, and partial numbers are rejected rather than stored as 0. */
export function creditDays(value: string): number | null {
  const cleaned = value.trim()
  if (!/^\d+$/.test(cleaned)) {
    return null
  }
  const days = Number(cleaned)
  if (!Number.isSafeInteger(days) || days > 3650) {
    return null
  }
  return days
}

const STATES: Record<string, string> = {
  "32": "Kerala",
  "33": "Tamil Nadu",
  "29": "Karnataka",
  "27": "Maharashtra",
  "36": "Telangana",
  "37": "Andhra Pradesh",
  "07": "Delhi",
  "24": "Gujarat",
  "34": "Puducherry",
}

export function stateOf(gstin: string): string {
  const code = gstin.slice(0, 2)
  if (!/^\d\d$/.test(code)) {
    return ""
  }
  return STATES[code] ?? `State code ${code}`
}

export const BRANDS = [
  { id: "MRF", name: "MRF", color: "#579bfc" },
  { id: "APL", name: "Apollo", color: "#a25ddc" },
  { id: "CEAT", name: "CEAT", color: "#fdab3d" },
  { id: "BS", name: "Bridgestone", color: "#225091" },
  { id: "YK", name: "Yokohama", color: "#ff5ac4" },
  { id: "GY", name: "Goodyear", color: "#ffcb00" },
  { id: "JK", name: "JK Tyre", color: "#bb3354" },
  { id: "CON", name: "Continental", color: "#7f5347" },
] as const

export const ROLE_INFO = {
  owner: { n: "Owner", can: "Everything, including settings and users", not: "—" },
  manager: { n: "Manager", can: "Billing, stock, prices, purchases, reports, approvals", not: "Users and business settings" },
  counter: { n: "Counter", can: "Billing, customers, enquiries, complaints", not: "Cost price, margins, supplier bills" },
  accounts: { n: "Accounts", can: "Purchases, supplier payments, GST, Tally export", not: "Changing prices or giving discounts" },
} as const

export function inr(value: number): string {
  const negative = value < 0
  const digits = String(Math.round(Math.abs(value)))
  const grouped = digits.length <= 3 ? digits : `${groupHead(digits.slice(0, -3))},${digits.slice(-3)}`
  return `${negative ? "−₹" : "₹"}${grouped}`
}

function groupHead(head: string): string {
  const parts: string[] = []
  let rest = head
  while (rest.length > 0) {
    parts.unshift(rest.slice(-2))
    rest = rest.slice(0, -2)
  }
  return parts.join(",")
}

export function stockValue(value: number): string {
  return inr(value)
}

export function countLabel(value: number): string {
  return Math.round(value).toLocaleString("en-IN")
}

export function percentLabel(value: string): string {
  const number = Number(value)
  if (!number) {
    return "—"
  }
  return `${Number(number.toFixed(2))}%`
}

export function whenLabel(value: string): string {
  return new Date(value).toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  })
}
