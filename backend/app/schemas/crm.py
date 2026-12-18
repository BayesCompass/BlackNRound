from datetime import date

from pydantic import BaseModel


class EnquiryCallRead(BaseModel):
    id: int
    call_date: date
    outcome: str
    lost_reason: str | None
    next_follow_up: date | None
    note: str | None


class EnquiryRead(BaseModel):
    id: int
    enquiry_date: date
    customer_name: str
    mobile: str | None
    source: str
    requirement: str | None
    status: str
    lost_reason: str | None
    next_follow_up: date | None
    called: bool
    first_call_date: date | None
    calls: list[EnquiryCallRead]


class EnquiryCreate(BaseModel):
    customer_name: str | None = None
    mobile: str | None = None
    source: str | None = None
    requirement: str | None = None
    enquiry_date: date | None = None


class EnquiryCallCreate(BaseModel):
    outcome: str | None = None
    follow_up: str | None = None
    lost_reason: str | None = None
    note: str | None = None


class SourceCount(BaseModel):
    source: str
    enquiry_count: int
    called_count: int
    not_called_count: int


class PeriodCount(BaseModel):
    enquiry_count: int
    called_count: int
    not_called_count: int


class EnquirySummary(BaseModel):
    enquiry_count: int
    called_count: int
    not_called_count: int
    called_percent: int
    last_seven_days: PeriodCount
    by_source: list[SourceCount]
    top_source: str | None


class EnquiryList(BaseModel):
    period_label: str
    date_from: date
    date_to: date
    summary: EnquirySummary
    items: list[EnquiryRead]


class PipelineCallRead(BaseModel):
    id: int
    call_date: date
    outcome: str
    note: str | None


class PipelineCallCreate(BaseModel):
    outcome: str | None = None
    stage: str | None = None
    follow_up: str | None = None
    note: str | None = None


class PipelineAccountRead(BaseModel):
    id: int
    business_name: str
    business_type: str
    contact_name: str | None
    mobile: str | None
    vehicle_count: int
    tyres_per_year: int
    current_supplier: str
    stage: str
    next_follow_up: date | None
    call_count: int
    last_call: PipelineCallRead | None
    calls: list[PipelineCallRead]


class PipelineAccountCreate(BaseModel):
    business_name: str | None = None
    business_type: str | None = None
    contact_name: str | None = None
    mobile: str | None = None
    vehicle_count: int | None = None
    tyres_per_year: int | None = None
    current_supplier: str | None = None


class PipelineAccountUpdate(BaseModel):
    business_name: str | None = None
    business_type: str | None = None
    contact_name: str | None = None
    mobile: str | None = None
    vehicle_count: int | None = None
    tyres_per_year: int | None = None
    current_supplier: str | None = None
    stage: str | None = None


class WeekWindow(BaseModel):
    start: date
    end: date
    calls: int


class PipelineSummary(BaseModel):
    calls_this_week: int
    calls_last_week: int
    target_met: bool
    shortfall: int
    due_today: int
    overdue: int
    open_tyres_per_year: int
    open_account_count: int
    won_account_count: int
    stuck_stage: str | None
    stuck_count: int
    largest_open_account_id: int | None
    weeks: list[WeekWindow]


class PipelineList(BaseModel):
    weekly_call_target: int
    summary: PipelineSummary
    items: list[PipelineAccountRead]


class PipelineSettingsRead(BaseModel):
    weekly_call_target: int


class PipelineSettingsUpdate(BaseModel):
    weekly_call_target: int | None = None

