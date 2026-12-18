"""Shared stock lots and the purchase documents that create them.

Opening stock and purchases both write stock_lots. Source tells them apart.
Movements are append-only. Posted invoices are not rewritten.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

LOT_SOURCES = ("purchase", "opening")
MOVEMENT_KINDS = ("receipt", "opening", "sale", "transfer_out", "transfer_in")
PAYMENT_MODES = ("Cash", "UPI", "Card", "Bank transfer", "Cheque", "Credit note")
CREDIT_ADJUSTMENTS = ("Against invoice", "On account")
EXPENSE_HEADS = (
    "Staff tea & food",
    "Fuel & conveyance",
    "Loading & freight",
    "Shop upkeep",
    "Staff advance",
    "Other",
)


def _sql_in(column: str, values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{value}'" for value in values)
    return f"{column} IN ({quoted})"


class PurchaseInvoice(Base):
    __tablename__ = "purchase_invoices"
    __table_args__ = (
        CheckConstraint("taxable_amount >= 0 AND gst_amount >= 0 AND total_amount >= 0", name="amounts"),
        CheckConstraint("paid_amount >= 0 AND paid_amount <= total_amount + 1", name="paid"),
        CheckConstraint("cash_discount_percent >= 0 AND cash_discount_percent <= 100", name="cash_discount"),
        UniqueConstraint("dealer_setup_id", "idempotency_key", name="uq_purchase_invoices_dealer_idempotency"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False)
    invoice_number: Mapped[str] = mapped_column(String(80), nullable=False)
    invoice_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    brand_code: Mapped[str] = mapped_column(String(8), nullable=False)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False)
    taxable_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    gst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    paid_on: Mapped[date | None] = mapped_column(Date)
    cash_discount_percent: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    interstate: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    posted_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    purchase_order_id: Mapped[int | None] = mapped_column(ForeignKey("purchase_orders.id", ondelete="RESTRICT"))
    document_id: Mapped[int | None] = mapped_column(ForeignKey("invoice_documents.id", ondelete="RESTRICT"))
    idempotency_key: Mapped[str | None] = mapped_column(String(80))
    supplier_gstin: Mapped[str] = mapped_column(String(15), nullable=False, server_default="")
    cgst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    sgst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    igst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class PurchaseLine(Base):
    __tablename__ = "purchase_lines"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity"),
        CheckConstraint("rate >= 0 AND trade_percent >= 0 AND trade_percent <= 100", name="rate"),
        CheckConstraint("taxable_amount >= 0 AND unit_cost >= 0 AND gst_rate >= 0", name="money"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("purchase_invoices.id", ondelete="RESTRICT"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), nullable=False)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False)
    description: Mapped[str] = mapped_column(String(200), nullable=False, server_default="")
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    rate: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    trade_percent: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    gst_rate: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    taxable_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    dot: Mapped[str] = mapped_column(String(16), nullable=False, server_default="")
    purchase_order_line_id: Mapped[int | None] = mapped_column(ForeignKey("purchase_order_lines.id", ondelete="RESTRICT"))
    hsn: Mapped[str] = mapped_column(String(32), nullable=False, server_default="")
    cgst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    sgst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    igst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")


class StockLot(Base):
    __tablename__ = "stock_lots"
    __table_args__ = (
        CheckConstraint(_sql_in("source", LOT_SOURCES), name="source"),
        CheckConstraint("quantity_received > 0 AND quantity_unsold >= 0 AND quantity_unsold <= quantity_received", name="quantity"),
        CheckConstraint("unit_cost >= 0", name="unit_cost"),
        CheckConstraint(
            "(source = 'purchase' AND purchase_line_id IS NOT NULL) OR (source = 'opening' AND purchase_line_id IS NULL)",
            name="source_link",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), nullable=False)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    purchase_line_id: Mapped[int | None] = mapped_column(ForeignKey("purchase_lines.id", ondelete="RESTRICT"), unique=True)
    quantity_received: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_unsold: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    dot: Mapped[str] = mapped_column(String(16), nullable=False, server_default="")
    received_on: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class StockMovement(Base):
    __tablename__ = "stock_movements"
    __table_args__ = (CheckConstraint(_sql_in("kind", MOVEMENT_KINDS), name="kind"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    lot_id: Mapped[int] = mapped_column(ForeignKey("stock_lots.id", ondelete="RESTRICT"), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False)
    purchase_line_id: Mapped[int | None] = mapped_column(ForeignKey("purchase_lines.id", ondelete="RESTRICT"))
    occurred_on: Mapped[date] = mapped_column(Date, nullable=False)
    note: Mapped[str] = mapped_column(String(200), nullable=False, server_default="")
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class SupplierPayment(Base):
    __tablename__ = "supplier_payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint(_sql_in("mode", PAYMENT_MODES), name="mode"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("purchase_invoices.id", ondelete="RESTRICT"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    reference: Mapped[str] = mapped_column(String(80), nullable=False, server_default="")
    paid_on: Mapped[date] = mapped_column(Date, nullable=False)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class SupplierCreditNote(Base):
    __tablename__ = "supplier_credit_notes"
    __table_args__ = (
        CheckConstraint("amount > 0 AND taxable_amount >= 0 AND gst_amount >= 0", name="amount"),
        CheckConstraint(_sql_in("adjustment", CREDIT_ADJUSTMENTS), name="adjustment"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False)
    purchase_invoice_id: Mapped[int | None] = mapped_column(ForeignKey("purchase_invoices.id", ondelete="RESTRICT"))
    scheme_id: Mapped[int | None] = mapped_column(ForeignKey("schemes.id", ondelete="RESTRICT"))
    reference: Mapped[str] = mapped_column(String(80), nullable=False, server_default="")
    reason: Mapped[str] = mapped_column(String(80), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    taxable_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    gst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    adjustment: Mapped[str] = mapped_column(String(20), nullable=False)
    note_date: Mapped[date] = mapped_column(Date, nullable=False)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class InvoiceDocument(Base):
    """Uploaded supplier invoice. The bytes live outside the web root."""

    __tablename__ = "invoice_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    original_name: Mapped[str] = mapped_column(String(180), nullable=False)
    content_type: Mapped[str] = mapped_column(String(80), nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_name: Mapped[str] = mapped_column(String(80), nullable=False)
    extraction_status: Mapped[str] = mapped_column(String(24), nullable=False, server_default="manual")
    extraction_json: Mapped[str] = mapped_column(Text, nullable=False, server_default="{}")
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    purchase_invoice_id: Mapped[int | None] = mapped_column(ForeignKey("purchase_invoices.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class CashExpense(Base):
    __tablename__ = "cash_expenses"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint(_sql_in("head", EXPENSE_HEADS), name="head"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    head: Mapped[str] = mapped_column(String(40), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    note: Mapped[str] = mapped_column(String(200), nullable=False, server_default="")
    spent_on: Mapped[date] = mapped_column(Date, nullable=False)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
