"""Purchase orders, customer sales orders, and the records that keep their IDs unique.

A purchase order does not create stock. Stock lots are written only when inward posts
a receipt. A sales order does not deduct stock. The sales bill written later does.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

ORDER_KINDS = ("purchase", "sales")
PURCHASE_ORDER_STATUSES = (
    "Draft",
    "Placed",
    "Confirmed by Supplier",
    "Partially Received",
    "Received",
    "Delayed",
    "Cancelled",
)
SALES_ORDER_STATUSES = (
    "Order Placed",
    "Payment Pending",
    "Partially Paid",
    "Confirmed",
    "Processing",
    "Ready for Delivery",
    "Dispatched",
    "Delivered",
    "Cancelled",
)
EMAIL_KINDS = ("order_received",)
EMAIL_STATUSES = ("pending", "sent", "failed", "unconfigured")


def _sql_in(column: str, values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{value}'" for value in values)
    return f"{column} IN ({quoted})"


class OrderSequence(Base):
    __tablename__ = "order_sequences"
    __table_args__ = (
        UniqueConstraint("dealer_setup_id", "kind", "year", name="uq_order_sequences_dealer_kind_year"),
        CheckConstraint(_sql_in("kind", ORDER_KINDS), name="kind"),
        CheckConstraint("last_number >= 0", name="last_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"
    __table_args__ = (
        UniqueConstraint("dealer_setup_id", "number", name="uq_purchase_orders_dealer_number"),
        UniqueConstraint("dealer_setup_id", "idempotency_key", name="uq_purchase_orders_dealer_key"),
        CheckConstraint(_sql_in("status", PURCHASE_ORDER_STATUSES), name="status"),
        CheckConstraint("total_amount >= 0 AND paid_amount >= 0 AND paid_amount <= total_amount", name="amounts"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False)
    number: Mapped[str] = mapped_column(String(20), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(80), nullable=False)
    ordered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    notes: Mapped[str] = mapped_column(String(400), nullable=False, server_default="")
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class PurchaseOrderLine(Base):
    __tablename__ = "purchase_order_lines"
    __table_args__ = (
        UniqueConstraint("order_id", "product_id", name="uq_purchase_order_lines_order_product"),
        CheckConstraint("quantity > 0 AND received_quantity >= 0 AND received_quantity <= quantity", name="quantity"),
        CheckConstraint("unit_cost >= 0", name="unit_cost"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    received_quantity: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)


class PurchaseOrderPayment(Base):
    __tablename__ = "purchase_order_payments"
    __table_args__ = (
        UniqueConstraint("dealer_setup_id", "idempotency_key", name="uq_purchase_order_payments_dealer_key"),
        CheckConstraint("amount > 0", name="amount"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    order_id: Mapped[int] = mapped_column(ForeignKey("purchase_orders.id", ondelete="RESTRICT"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    reference: Mapped[str] = mapped_column(String(80), nullable=False, server_default="")
    idempotency_key: Mapped[str] = mapped_column(String(80), nullable=False)
    paid_on: Mapped[date] = mapped_column(Date, nullable=False)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class PurchaseOrderEvent(Base):
    __tablename__ = "purchase_order_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False)
    from_status: Mapped[str] = mapped_column(String(32), nullable=False, server_default="")
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    detail: Mapped[str] = mapped_column(String(240), nullable=False, server_default="")
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class SalesOrder(Base):
    __tablename__ = "sales_orders"
    __table_args__ = (
        UniqueConstraint("dealer_setup_id", "number", name="uq_sales_orders_dealer_number"),
        UniqueConstraint("dealer_setup_id", "idempotency_key", name="uq_sales_orders_dealer_key"),
        UniqueConstraint("sales_bill_id", name="uq_sales_orders_bill"),
        CheckConstraint(_sql_in("status", SALES_ORDER_STATUSES), name="status"),
        CheckConstraint("discount_percent >= 0 AND discount_percent <= 100", name="discount"),
        CheckConstraint(
            "taxable_amount >= 0 AND gst_amount >= 0 AND total_amount >= 0 AND paid_amount >= 0 AND paid_amount <= total_amount",
            name="amounts",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"))
    sales_bill_id: Mapped[int | None] = mapped_column(ForeignKey("sales_bills.id", ondelete="RESTRICT"))
    number: Mapped[str] = mapped_column(String(20), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(80), nullable=False)
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(10), nullable=True)
    email: Mapped[str] = mapped_column(String(160), nullable=False, server_default="")
    company_name: Mapped[str] = mapped_column(String(160), nullable=False, server_default="")
    customer_details: Mapped[str] = mapped_column(String(400), nullable=False, server_default="")
    segment: Mapped[str] = mapped_column(String(20), nullable=False, server_default="Private")
    ordered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    fulfil_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    notes: Mapped[str] = mapped_column(String(400), nullable=False, server_default="")
    discount_percent: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, server_default="0")
    discount_reason: Mapped[str] = mapped_column(String(40), nullable=False, server_default="")
    taxable_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    gst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class SalesOrderLine(Base):
    __tablename__ = "sales_order_lines"
    __table_args__ = (
        UniqueConstraint("order_id", "product_id", name="uq_sales_order_lines_order_product"),
        CheckConstraint("quantity > 0 AND unit_price > 0 AND gst_rate >= 0", name="quantity"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("sales_orders.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    gst_rate: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)


class SalesOrderPayment(Base):
    __tablename__ = "sales_order_payments"
    __table_args__ = (
        UniqueConstraint("dealer_setup_id", "idempotency_key", name="uq_sales_order_payments_dealer_key"),
        CheckConstraint("amount > 0", name="amount"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    order_id: Mapped[int] = mapped_column(ForeignKey("sales_orders.id", ondelete="RESTRICT"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    reference: Mapped[str] = mapped_column(String(80), nullable=False, server_default="")
    idempotency_key: Mapped[str] = mapped_column(String(80), nullable=False)
    paid_on: Mapped[date] = mapped_column(Date, nullable=False)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class SalesOrderEvent(Base):
    __tablename__ = "sales_order_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("sales_orders.id", ondelete="CASCADE"), nullable=False)
    from_status: Mapped[str] = mapped_column(String(32), nullable=False, server_default="")
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    detail: Mapped[str] = mapped_column(String(240), nullable=False, server_default="")
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class SalesOrderEmail(Base):
    __tablename__ = "sales_order_emails"
    __table_args__ = (
        UniqueConstraint("dealer_setup_id", "idempotency_key", name="uq_sales_order_emails_dealer_key"),
        CheckConstraint(_sql_in("kind", EMAIL_KINDS), name="kind"),
        CheckConstraint(_sql_in("status", EMAIL_STATUSES), name="status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    order_id: Mapped[int] = mapped_column(ForeignKey("sales_orders.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    recipient: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    error: Mapped[str] = mapped_column(String(400), nullable=False, server_default="")
    idempotency_key: Mapped[str] = mapped_column(String(80), nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class OpeningStockSubmission(Base):
    __tablename__ = "opening_stock_submissions"
    __table_args__ = (
        UniqueConstraint("dealer_setup_id", "idempotency_key", name="uq_opening_stock_submissions_dealer_key"),
        CheckConstraint("quantity > 0 AND value >= 0", name="quantity"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(80), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
