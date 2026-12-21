"""Customers, sales bills, payments, lost sales, and complaints.

Prices, GST, services, and stock stay on the catalogue and inventory tables.
These rows store the workshop's own bills and complaints.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

SEGMENTS = ("Private", "Taxi", "Fleet", "Corporate", "Two-wheeler")
BILL_PAYMENTS = ("Cash", "UPI", "Card", "Bank transfer", "Cheque")
LOST_SALE_REASONS = (
    "Price too high",
    "Size out of stock",
    "Brand not stocked",
    "Will come back",
    "Bought elsewhere",
    "Just enquiring",
)
DISCOUNT_REASONS = (
    "Regular customer",
    "Fleet / taxi",
    "Match a competitor price",
    "Bulk purchase",
    "Festival offer",
    "Other",
)
COMPLAINT_REASONS = (
    "Cut or bulge",
    "Early wear",
    "Uneven wear",
    "Puncture",
    "Vibration",
    "Noise",
    "Defect",
    "Other",
)
COMPLAINT_STATUSES = ("Open", "Sent to brand", "Resolved")
TALLY_STATES = ("Pending", "Synced")


def _sql_in(column: str, values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{value}'" for value in values)
    return f"{column} IN ({quoted})"


class Customer(Base):
    __tablename__ = "customers"
    __table_args__ = (
        UniqueConstraint("dealer_setup_id", "mobile", name="uq_customers_dealer_mobile"),
        UniqueConstraint("dealer_setup_id", "source_customer_id", name="uq_customers_dealer_source_id"),
        CheckConstraint(_sql_in("segment", SEGMENTS), name="segment"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    mobile: Mapped[str | None] = mapped_column(String(10))
    source_customer_id: Mapped[str | None] = mapped_column(String(32))
    needs_review: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    segment: Mapped[str] = mapped_column(String(20), nullable=False, server_default="Private")
    gstin: Mapped[str] = mapped_column(String(15), nullable=False, server_default="")
    email: Mapped[str] = mapped_column(String(160), nullable=False, server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Vehicle(Base):
    __tablename__ = "vehicles"
    __table_args__ = (UniqueConstraint("customer_id", "reg_key", name="uq_vehicles_customer_reg"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    vehicle_no: Mapped[str] = mapped_column(String(20), nullable=False)
    reg_key: Mapped[str] = mapped_column(String(20), nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False, server_default="")
    size: Mapped[str] = mapped_column(String(32), nullable=False, server_default="")
    odometer: Mapped[int | None] = mapped_column(Integer)
    needs_review: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")


class SalesBill(Base):
    __tablename__ = "sales_bills"
    __table_args__ = (
        UniqueConstraint("dealer_setup_id", "number", name="uq_sales_bills_dealer_number"),
        UniqueConstraint("dealer_setup_id", "idempotency_key", name="uq_sales_bills_dealer_key"),
        CheckConstraint(_sql_in("payment_mode", BILL_PAYMENTS), name="payment_mode"),
        CheckConstraint(_sql_in("segment", SEGMENTS), name="segment"),
        CheckConstraint(_sql_in("tally_status", TALLY_STATES), name="tally_status"),
        CheckConstraint("taxable_amount >= 0 AND gst_amount >= 0 AND total_amount >= 0", name="amounts"),
        CheckConstraint("paid_amount >= 0", name="paid"),
        CheckConstraint("discount_percent >= 0 AND discount_percent <= 100", name="discount"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False)
    number: Mapped[str] = mapped_column(String(40), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(80), nullable=False)
    bill_date: Mapped[date] = mapped_column(Date, nullable=False)
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(10))
    segment: Mapped[str] = mapped_column(String(20), nullable=False)
    vehicle_no: Mapped[str] = mapped_column(String(20), nullable=False, server_default="")
    model: Mapped[str] = mapped_column(String(80), nullable=False, server_default="")
    odometer: Mapped[int | None] = mapped_column(Integer)
    customer_gstin: Mapped[str] = mapped_column(String(15), nullable=False, server_default="")
    email: Mapped[str] = mapped_column(String(160), nullable=False, server_default="")
    payment_mode: Mapped[str] = mapped_column(String(20), nullable=False)
    discount_percent: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    discount_reason: Mapped[str] = mapped_column(String(40), nullable=False, server_default="")
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    offer_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    list_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    tyre_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    service_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    free_service_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    taxable_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    gst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    interstate: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    service_only: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    tyre_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    tally_status: Mapped[str] = mapped_column(String(12), nullable=False, server_default="Pending")
    footer_note: Mapped[str] = mapped_column(String(240), nullable=False, server_default="")
    requirement_size: Mapped[str] = mapped_column(String(32), nullable=False, server_default="")
    requirement_qty: Mapped[int | None] = mapped_column(Integer)
    current_tyre: Mapped[str] = mapped_column(String(40), nullable=False, server_default="")
    condition: Mapped[str] = mapped_column(String(20), nullable=False, server_default="")
    usage: Mapped[str] = mapped_column(String(40), nullable=False, server_default="")
    wants: Mapped[str] = mapped_column(String(40), nullable=False, server_default="")
    posted_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class SalesBillLine(Base):
    __tablename__ = "sales_bill_lines"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity"),
        CheckConstraint("list_price >= 0 AND price >= 0 AND amount >= 0", name="money"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    bill_id: Mapped[int] = mapped_column(ForeignKey("sales_bills.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), nullable=False)
    brand_code: Mapped[str] = mapped_column(String(8), nullable=False)
    brand_name: Mapped[str] = mapped_column(String(40), nullable=False)
    size: Mapped[str] = mapped_column(String(32), nullable=False)
    pattern: Mapped[str] = mapped_column(String(40), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    list_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    rsp_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    gst_rate: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    hsn: Mapped[str] = mapped_column(String(32), nullable=False)


class SalesBillService(Base):
    __tablename__ = "sales_bill_services"
    __table_args__ = (CheckConstraint("quantity > 0 AND rate >= 0 AND amount >= 0", name="money"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    bill_id: Mapped[int] = mapped_column(ForeignKey("sales_bills.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(40), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    rate: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    free: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    free_reason: Mapped[str] = mapped_column(String(40), nullable=False, server_default="")
    gst_rate: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    hsn: Mapped[str] = mapped_column(String(32), nullable=False)


class CustomerPayment(Base):
    __tablename__ = "customer_payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint(_sql_in("mode", BILL_PAYMENTS), name="mode"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    bill_id: Mapped[int] = mapped_column(ForeignKey("sales_bills.id", ondelete="RESTRICT"), nullable=False, unique=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    paid_on: Mapped[date] = mapped_column(Date, nullable=False)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class LostSale(Base):
    __tablename__ = "lost_sales"
    __table_args__ = (
        CheckConstraint(_sql_in("reason", LOST_SALE_REASONS), name="reason"),
        CheckConstraint("quantity > 0", name="quantity"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    enquiry_id: Mapped[int | None] = mapped_column(ForeignKey("enquiries.id", ondelete="SET NULL"))
    lost_on: Mapped[date] = mapped_column(Date, nullable=False)
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(10), nullable=True)
    vehicle_no: Mapped[str] = mapped_column(String(20), nullable=False, server_default="")
    size: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(40), nullable=False)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Complaint(Base):
    __tablename__ = "complaints"
    __table_args__ = (
        CheckConstraint(_sql_in("reason", COMPLAINT_REASONS), name="reason"),
        CheckConstraint(_sql_in("status", COMPLAINT_STATUSES), name="status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id", ondelete="SET NULL"))
    complained_on: Mapped[date] = mapped_column(Date, nullable=False)
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(10), nullable=True)
    vehicle_no: Mapped[str] = mapped_column(String(20), nullable=False, server_default="")
    brand_code: Mapped[str] = mapped_column(String(8), nullable=False)
    size: Mapped[str] = mapped_column(String(32), nullable=False)
    sales_bill_id: Mapped[int | None] = mapped_column(ForeignKey("sales_bills.id", ondelete="RESTRICT"))
    sales_bill_line_id: Mapped[int | None] = mapped_column(ForeignKey("sales_bill_lines.id", ondelete="RESTRICT"))
    reason: Mapped[str] = mapped_column(String(40), nullable=False)
    note: Mapped[str] = mapped_column(String(240), nullable=False, server_default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="Open")
    resolution: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    resolved_on: Mapped[date | None] = mapped_column(Date)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class ComplaintEvent(Base):
    __tablename__ = "complaint_events"
    __table_args__ = (CheckConstraint(_sql_in("status", COMPLAINT_STATUSES), name="status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    complaint_id: Mapped[int] = mapped_column(ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    resolution: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
