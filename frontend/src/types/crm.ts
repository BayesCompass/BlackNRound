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
  mobile: string | null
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

export type BusinessType =
  | "taxi_operator"
  | "fleet"
  | "school_buses"
  | "corporate"
  | "car_rental"
  | "transporter"

export type PipelineStage = "lead" | "contacted" | "quote" | "won" | "lost"

export type PipelineOutcome =
  | "interested"
  | "call_back"
  | "quote_sent"
  | "visit_booked"
  | "order_placed"
  | "not_now"
  | "no_answer"
  | "won"
  | "lost"

export type PipelineCall = {
  id: number
  call_date: string
  outcome: string
  note: string | null
}

export type PipelineAccount = {
  id: number
  business_name: string
  business_type: BusinessType
  contact_name: string | null
  mobile: string | null
  vehicle_count: number
  tyres_per_year: number
  current_supplier: string
  stage: PipelineStage
  next_follow_up: string | null
  call_count: number
  last_call: PipelineCall | null
  calls: PipelineCall[]
}

export type WeekWindow = {
  start: string
  end: string
  calls: number
}

export type PipelineSummary = {
  calls_this_week: number
  calls_last_week: number
  target_met: boolean
  shortfall: number
  due_today: number
  overdue: number
  open_tyres_per_year: number
  open_account_count: number
  won_account_count: number
  stuck_stage: PipelineStage | null
  stuck_count: number
  largest_open_account_id: number | null
  weeks: WeekWindow[]
}

export type PipelineList = {
  weekly_call_target: number
  summary: PipelineSummary
  items: PipelineAccount[]
}

export type PipelineAccountDraft = {
  business_name: string
  business_type: BusinessType
  contact_name: string | null
  mobile: string | null
  vehicle_count: number
  tyres_per_year: number
  current_supplier: string
}

export type PipelineAccountPatch = Partial<PipelineAccountDraft> & {
  stage?: PipelineStage
}

export type PipelineCallDraft = {
  outcome: PipelineOutcome
  stage: PipelineStage
  follow_up: FollowUpChoice
  note: string | null
}

export type PipelineSettings = {
  weekly_call_target: number
}
