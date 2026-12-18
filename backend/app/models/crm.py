from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

ENQUIRY_SOURCES = ("walk_in_no_purchase", "phone_call", "instagram", "customer_referral")
ENQUIRY_STATUSES = ("open", "lost")
LOST_REASONS = (
    "price_too_high",
    "size_out_of_stock",
    "brand_not_stocked",
    "bought_elsewhere",
    "not_now",
    "no_answer",
)
ENQUIRY_OUTCOMES = ("called", "will_come_in", "call_again_later", "no_answer", "not_buying")
BUSINESS_TYPES = ("taxi_operator", "fleet", "school_buses", "corporate", "car_rental", "transporter")
PIPELINE_STAGES = ("lead", "contacted", "quote", "won", "lost")
PIPELINE_OUTCOMES = (
    "interested",
    "call_back",
    "quote_sent",
    "visit_booked",
    "order_placed",
    "not_now",
    "no_answer",
    "won",
    "lost",
)


def _sql_in(column: str, values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{value}'" for value in values)
    return f"{column} IN ({quoted})"


def _sql_in_or_null(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IS NULL OR {_sql_in(column, values)}"


class CrmSettings(Base):
    """One workshop row for CRM settings. The weekly call target lives here once."""

    __tablename__ = "crm_settings"
    __table_args__ = (
        CheckConstraint("singleton_key IS TRUE", name="singleton"),
        CheckConstraint("weekly_call_target >= 1", name="weekly_call_target_min"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    singleton_key: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", unique=True)
    weekly_call_target: Mapped[int] = mapped_column(Integer, nullable=False, server_default="20")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Enquiry(Base):
    """An inbound enquiry. It is not a customer record."""

    __tablename__ = "enquiries"
    __table_args__ = (
        CheckConstraint(_sql_in("source", ENQUIRY_SOURCES), name="source"),
        CheckConstraint(_sql_in("status", ENQUIRY_STATUSES), name="status"),
        CheckConstraint(_sql_in_or_null("lost_reason", LOST_REASONS), name="lost_reason"),
        CheckConstraint("status <> 'open' OR lost_reason IS NULL", name="open_has_no_lost_reason"),
        CheckConstraint("status <> 'lost' OR lost_reason IS NOT NULL", name="lost_has_reason"),
        CheckConstraint("status <> 'lost' OR next_follow_up IS NULL", name="lost_has_no_follow_up"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    enquiry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    mobile: Mapped[str | None] = mapped_column(String(10), nullable=True, index=True)
    source: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    requirement: Mapped[str | None] = mapped_column(String(240))
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="open", index=True)
    lost_reason: Mapped[str | None] = mapped_column(String(40))
    next_follow_up: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    calls: Mapped[list["EnquiryCall"]] = relationship(back_populates="enquiry")


class EnquiryCall(Base):
    """One recorded call or follow-up on an enquiry."""

    __tablename__ = "enquiry_calls"
    __table_args__ = (
        CheckConstraint(_sql_in("outcome", ENQUIRY_OUTCOMES), name="outcome"),
        CheckConstraint(_sql_in_or_null("lost_reason", LOST_REASONS), name="lost_reason"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    enquiry_id: Mapped[int] = mapped_column(ForeignKey("enquiries.id", ondelete="CASCADE"), nullable=False, index=True)
    call_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    outcome: Mapped[str] = mapped_column(String(40), nullable=False)
    lost_reason: Mapped[str | None] = mapped_column(String(40))
    next_follow_up: Mapped[date | None] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    enquiry: Mapped[Enquiry] = relationship(back_populates="calls")


class PipelineAccount(Base):
    """An outbound business account. It is not an enquiry."""

    __tablename__ = "pipeline_accounts"
    __table_args__ = (
        CheckConstraint(_sql_in("business_type", BUSINESS_TYPES), name="business_type"),
        CheckConstraint("vehicle_count >= 0 AND vehicle_count <= 100000", name="vehicle_count_range"),
        CheckConstraint("tyres_per_year >= 0 AND tyres_per_year <= 1000000", name="tyres_per_year_range"),
        CheckConstraint(_sql_in("stage", PIPELINE_STAGES), name="stage"),
        CheckConstraint("stage <> 'lost' OR next_follow_up IS NULL", name="lost_has_no_follow_up"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    business_name: Mapped[str] = mapped_column(String(160), nullable=False)
    business_type: Mapped[str] = mapped_column(String(40), nullable=False)
    contact_name: Mapped[str | None] = mapped_column(String(120))
    mobile: Mapped[str | None] = mapped_column(String(10))
    vehicle_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    tyres_per_year: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    current_supplier: Mapped[str] = mapped_column(String(160), nullable=False)
    stage: Mapped[str] = mapped_column(String(20), nullable=False, server_default="lead", index=True)
    next_follow_up: Mapped[date | None] = mapped_column(Date, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    calls: Mapped[list["PipelineCall"]] = relationship(back_populates="account")


class PipelineCall(Base):
    """One recorded call on a pipeline account."""

    __tablename__ = "pipeline_calls"
    __table_args__ = (CheckConstraint(_sql_in("outcome", PIPELINE_OUTCOMES), name="outcome"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    pipeline_account_id: Mapped[int] = mapped_column(
        ForeignKey("pipeline_accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    call_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    outcome: Mapped[str] = mapped_column(String(40), nullable=False)
    note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    account: Mapped[PipelineAccount] = relationship(back_populates="calls")
