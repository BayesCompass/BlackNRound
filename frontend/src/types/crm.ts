export type EnquirySource =
  | "walk_in_no_purchase"
  | "phone_call"
  | "instagram"
  | "customer_referral"

export type FollowUpOutcome = "will_come_in" | "call_again_later" | "no_answer" | "not_buying"

export type LostReason =
  | "price_too_high"
  | "size_out_of_stock"
  | "brand_not_stocked"
  | "bought_elsewhere"
  | "not_now"
  | "no_answer"

export type FollowUpChoice =
  | "tomorrow"
  | "in_3_days"
  | "in_a_week"
  | "in_2_weeks"
  | "in_a_month"
  | "no_follow_up"

export type CalledFilter = "not" | "called" | "all"

export type EnquiryCall = {
  id: number
  call_date: string
  outcome: string
  lost_reason: string | null
  next_follow_up: string | null
  note: string | null
}

export type Enquiry = {
  id: number
  enquiry_date: string
  customer_name: string
  mobile: string
  source: EnquirySource
  requirement: string | null
  status: "open" | "lost"
  lost_reason: string | null
  next_follow_up: string | null
  called: boolean
  first_call_date: string | null
  calls: EnquiryCall[]
}

export type SourceCount = {
  source: EnquirySource
  enquiry_count: number
  called_count: number
  not_called_count: number
}

export type PeriodCount = {
  enquiry_count: number
  called_count: number
  not_called_count: number
}

export type EnquirySummary = {
  enquiry_count: number
  called_count: number
  not_called_count: number
  called_percent: number
  last_seven_days: PeriodCount
  by_source: SourceCount[]
  top_source: EnquirySource | null
}

export type EnquiryList = {
  period_label: string
  date_from: string
  date_to: string
  summary: EnquirySummary
  items: Enquiry[]
}

export type EnquiryDraft = {
  customer_name: string
  mobile: string
  source: EnquirySource
  requirement: string | null
}

export type FollowUpDraft = {
  outcome: FollowUpOutcome
  follow_up: FollowUpChoice
  lost_reason?: LostReason
  note: string | null
}
