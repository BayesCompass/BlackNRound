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
    mobile: str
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

