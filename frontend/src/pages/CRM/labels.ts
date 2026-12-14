import type {
  BusinessType,
  EnquirySource,
  FollowUpChoice,
  FollowUpOutcome,
  LostReason,
  PipelineOutcome,
  PipelineStage,
} from "../../types/crm"

const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

export const sources: { code: EnquirySource; label: string; tone: string }[] = [
  { code: "walk_in_no_purchase", label: "Walk-in, didn't buy", tone: "amber" },
  { code: "phone_call", label: "Phone call", tone: "blue" },
  { code: "instagram", label: "Instagram", tone: "red" },
  { code: "customer_referral", label: "Customer referral", tone: "purple" },
]

export const outcomes: { code: FollowUpOutcome; label: string }[] = [
  { code: "will_come_in", label: "Will come in" },
  { code: "call_again_later", label: "Call again later" },
  { code: "no_answer", label: "No answer" },
  { code: "not_buying", label: "Not buying" },
]

export const lostReasons: { code: LostReason; label: string }[] = [
  { code: "price_too_high", label: "Price too high" },
  { code: "size_out_of_stock", label: "Size out of stock" },
  { code: "brand_not_stocked", label: "Brand not stocked" },
  { code: "bought_elsewhere", label: "Bought elsewhere" },
  { code: "not_now", label: "Not now" },
  { code: "no_answer", label: "No answer" },
]

export const followUpChoices: { code: FollowUpChoice; label: string }[] = [
  { code: "tomorrow", label: "Tomorrow" },
  { code: "in_3_days", label: "In 3 days" },
  { code: "in_a_week", label: "In a week" },
  { code: "in_2_weeks", label: "In 2 weeks" },
  { code: "in_a_month", label: "In a month" },
  { code: "no_follow_up", label: "No follow-up" },
]

const outcomeLabels: Record<string, string> = {
  called: "Called",
  ...Object.fromEntries(outcomes.map((item) => [item.code, item.label])),
}

const reasonLabels = Object.fromEntries(lostReasons.map((item) => [item.code, item.label]))

const tones: Record<string, string> = {
  amber: "bg-[#fff2d6] text-[#d48806]",
  blue: "bg-[#e6eeff] text-[#2563eb]",
  red: "bg-[#fde6ec] text-[#d9365a]",
  purple: "bg-[#f2e9fc] text-[#8b4ccf]",
  slate: "bg-[#e9ecf3] text-[#56607a]",
}

export function sourceByCode(code: string) {
  return sources.find((item) => item.code === code)
}

export function sourceLabel(code: string) {
  return sourceByCode(code)?.label ?? code
}

export function outcomeLabel(code: string) {
  return outcomeLabels[code] ?? code
}

export function reasonLabel(code: string) {
  return reasonLabels[code] ?? code
}

export function pillClass(tone: string) {
  return `inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${tones[tone] ?? tones.slate}`
}

/** Format a YYYY-MM-DD workshop date without shifting the calendar day. */
export function shortDate(iso: string) {
  const [, month, day] = iso.split("-")
  const monthIndex = Number(month) - 1
  if (!day || monthIndex < 0 || monthIndex > 11) {
    return iso
  }
  return `${Number(day)} ${months[monthIndex]}`
}

export const businessTypes: { code: BusinessType; label: string }[] = [
  { code: "taxi_operator", label: "Taxi operator" },
  { code: "fleet", label: "Fleet" },
  { code: "school_buses", label: "School buses" },
  { code: "corporate", label: "Corporate" },
  { code: "car_rental", label: "Car rental" },
  { code: "transporter", label: "Transporter" },
]

export const pipelineStages: { code: PipelineStage; label: string; border: string }[] = [
  { code: "lead", label: "Lead", border: "#56607a" },
  { code: "contacted", label: "Contacted", border: "#d48806" },
  { code: "quote", label: "Quote", border: "#8b4ccf" },
  { code: "won", label: "Won", border: "#f26a1b" },
  { code: "lost", label: "Lost", border: "#d9365a" },
]

export const pipelineOutcomes: { code: PipelineOutcome; label: string }[] = [
  { code: "interested", label: "Interested" },
  { code: "call_back", label: "Call back" },
  { code: "quote_sent", label: "Quote sent" },
  { code: "visit_booked", label: "Visit booked" },
  { code: "order_placed", label: "Order placed" },
  { code: "not_now", label: "Not now" },
  { code: "no_answer", label: "No answer" },
  { code: "won", label: "Won" },
  { code: "lost", label: "Lost" },
]

const businessTypeLabels = Object.fromEntries(businessTypes.map((item) => [item.code, item.label]))
const stageLabels = Object.fromEntries(pipelineStages.map((item) => [item.code, item.label]))
const pipelineOutcomeLabels = Object.fromEntries(pipelineOutcomes.map((item) => [item.code, item.label]))

export function businessTypeLabel(code: string) {
  return businessTypeLabels[code] ?? code
}

export function stageLabel(code: string) {
  return stageLabels[code] ?? code
}

export function pipelineOutcomeLabel(code: string) {
  return pipelineOutcomeLabels[code] ?? code
}

export function stageBorder(code: string) {
  return pipelineStages.find((item) => item.code === code)?.border ?? "#56607a"
}
