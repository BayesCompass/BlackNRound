import type { BusinessType, PipelineAccount, PipelineAccountDraft, PipelineStage } from "../../types/crm"

export const columnLimit = 4

export const arrowStages: PipelineStage[] = ["lead", "contacted", "quote", "won"]

export function workshopToday(now = new Date()) {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(now)
}

export function matchesSearch(account: PipelineAccount, query: string) {
  const needle = query.trim().toLowerCase()
  if (!needle) {
    return true
  }
  return [account.business_name, account.contact_name ?? "", account.mobile ?? ""].join("\n").toLowerCase().includes(needle)
}

export function columnAccounts(items: PipelineAccount[], stage: PipelineStage, today: string) {
  const matches = items.filter((account) => account.stage === stage)
  matches.sort(stage === "won" || stage === "lost" ? compareClosed : (left, right) => compareOpen(left, right, today))
  return matches
}

function compareOpen(left: PipelineAccount, right: PipelineAccount, today: string) {
  const leftToday = left.calls.some((call) => call.call_date === today) ? 1 : 0
  const rightToday = right.calls.some((call) => call.call_date === today) ? 1 : 0
  if (leftToday !== rightToday) {
    return rightToday - leftToday
  }
  const leftNext = left.next_follow_up ?? "9999-12-31"
  const rightNext = right.next_follow_up ?? "9999-12-31"
  if (leftNext !== rightNext) {
    return leftNext < rightNext ? -1 : 1
  }
  if (left.tyres_per_year !== right.tyres_per_year) {
    return right.tyres_per_year - left.tyres_per_year
  }
  return left.id - right.id
}

function compareClosed(left: PipelineAccount, right: PipelineAccount) {
  const leftDate = left.last_call?.call_date ?? ""
  const rightDate = right.last_call?.call_date ?? ""
  if (leftDate !== rightDate) {
    return leftDate < rightDate ? 1 : -1
  }
  const leftCall = left.last_call?.id ?? -1
  const rightCall = right.last_call?.id ?? -1
  if (leftCall !== rightCall) {
    return rightCall - leftCall
  }
  return right.id - left.id
}

export type DueKind = "overdue" | "today" | "later"

export function dueState(account: PipelineAccount, today: string): { kind: DueKind; date: string } | null {
  if (account.stage === "lost" || account.next_follow_up == null) {
    return null
  }
  if (account.next_follow_up < today) {
    return { kind: "overdue", date: account.next_follow_up }
  }
  if (account.next_follow_up === today) {
    return { kind: "today", date: account.next_follow_up }
  }
  return { kind: "later", date: account.next_follow_up }
}

export function arrowTarget(stage: PipelineStage, direction: "back" | "forward"): PipelineStage | null {
  const index = arrowStages.indexOf(stage)
  if (index < 0) {
    return null
  }
  const next = direction === "back" ? index - 1 : index + 1
  return arrowStages[next] ?? null
}

export type AccountFormValues = {
  business_name: string
  business_type: BusinessType
  contact_name: string
  mobile: string
  vehicle_count: string
  tyres_per_year: string
  current_supplier: string
}

export function accountFields(form: AccountFormValues): { error: string } | { value: PipelineAccountDraft } {
  const businessName = form.business_name.trim()
  if (!businessName || businessName.length > 160) {
    return { error: "Enter the business name." }
  }
  const contact = form.contact_name.trim()
  if (contact.length > 120) {
    return { error: "Choose a valid value." }
  }
  const mobileText = form.mobile.trim()
  let mobile: string | null = null
  if (mobileText) {
    const digits = mobileText.replace(/\D/g, "")
    if (digits.length !== 10 || !"6789".includes(digits[0] ?? "")) {
      return { error: "Enter a 10-digit mobile number, or leave the phone blank." }
    }
    mobile = digits
  }
  const vehicles = readCount(form.vehicle_count, 100_000, "Enter a vehicle count from 0 to 100000.")
  if (typeof vehicles === "string") {
    return { error: vehicles }
  }
  const tyres = readCount(form.tyres_per_year, 1_000_000, "Enter tyres a year from 0 to 1000000.")
  if (typeof tyres === "string") {
    return { error: tyres }
  }
  const supplier = form.current_supplier.trim()
  if (supplier.length > 160) {
    return { error: "Choose a valid value." }
  }
  return {
    value: {
      business_name: businessName,
      business_type: form.business_type,
      contact_name: contact || null,
      mobile,
      vehicle_count: vehicles,
      tyres_per_year: tyres,
      current_supplier: supplier,
    },
  }
}

function readCount(value: string, maximum: number, message: string) {
  const trimmed = value.trim()
  if (!trimmed) {
    return 0
  }
  if (!/^\d+$/.test(trimmed)) {
    return message
  }
  const parsed = Number(trimmed)
  if (parsed > maximum) {
    return message
  }
  return parsed
}

export function callNote(value: string): { error: string } | { value: string | null } {
  const cleaned = value.trim()
  if (cleaned.length > 500) {
    return { error: "Choose a valid value." }
  }
  return { value: cleaned || null }
}

/** A positive integer that differs from the stored target, or null when the field should be left unchanged. */
export function targetChange(text: string, stored: number) {
  const trimmed = text.trim()
  if (!/^\d+$/.test(trimmed)) {
    return null
  }
  const value = Number(trimmed)
  if (!Number.isSafeInteger(value) || value < 1 || value === stored) {
    return null
  }
  return value
}
