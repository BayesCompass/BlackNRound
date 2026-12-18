"""purchase orders, sales orders, order email attempts, and opening-stock submissions

Revision ID: e4b7c19a08d1
Revises: d8f2a61c4b90
Create Date: 2026-12-18 07:40:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e4b7c19a08d1"
down_revision: Union[str, Sequence[str], None] = "d8f2a61c4b90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_PREVIOUS_ACTIONS = (
    "'user.created', 'user.updated', 'user.deactivated', 'user.reactivated', "
    "'user.role_changed', 'user.locations_changed', 'user.password_reset', 'discount.updated', "
    "'auth.login', 'auth.logout', 'auth.login_failed', "
    "'business.updated', 'business.logo_added', 'business.logo_removed', 'gst.updated', "
    "'location.created', 'location.updated', 'location.removed', "
    "'supplier.created', 'supplier.updated', 'setup.completed', "
    "'product.created', 'product.prices_updated', 'product.discounts_updated', "
    "'product.scheme_created', 'product.gst_updated', 'product.services_updated', "
    "'inward.posted', 'inward.payment_recorded', 'inward.credit_note_recorded', 'inward.expense_added', "
    "'billing.posted', 'billing.lost_sale', 'complaint.created', 'complaint.updated'"
)
_NEW_ACTIONS = (
    _PREVIOUS_ACTIONS
    + ", 'opening.posted', 'purchase_order.created', 'purchase_order.updated', 'purchase_order.payment', "
    "'sales_order.created', 'sales_order.updated', 'sales_order.payment', 'sales_order.emailed', 'sales_order.billed'"
)

_PO_STATUSES = (
    "'Draft', 'Placed', 'Confirmed by Supplier', 'Partially Received', 'Received', 'Delayed', 'Cancelled'"
)
_SO_STATUSES = (
    "'Order Placed', 'Payment Pending', 'Partially Paid', 'Confirmed', 'Processing', "
    "'Ready for Delivery', 'Dispatched', 'Delivered', 'Cancelled'"
)


def upgrade() -> None:
    op.create_table(
        "order_sequences",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("last_number", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("dealer_setup_id", "kind", "year", name="uq_order_sequences_dealer_kind_year"),
        sa.CheckConstraint("kind IN ('purchase', 'sales')", name="kind"),
        sa.CheckConstraint("last_number >= 0", name="last_number"),
    )
    op.create_table(
        "purchase_orders",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("supplier_id", sa.Integer(), sa.ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("number", sa.String(20), nullable=False),
        sa.Column("idempotency_key", sa.String(80), nullable=False),
        sa.Column("ordered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("notes", sa.String(400), nullable=False, server_default=""),
        sa.Column("total_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("paid_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("dealer_setup_id", "number", name="uq_purchase_orders_dealer_number"),
        sa.UniqueConstraint("dealer_setup_id", "idempotency_key", name="uq_purchase_orders_dealer_key"),
        sa.CheckConstraint(f"status IN ({_PO_STATUSES})", name="status"),
        sa.CheckConstraint("total_amount >= 0 AND paid_amount >= 0 AND paid_amount <= total_amount", name="amounts"),
    )
    op.create_table(
        "purchase_order_lines",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("received_quantity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unit_cost", sa.Numeric(14, 2), nullable=False),
        sa.CheckConstraint("quantity > 0 AND received_quantity >= 0 AND received_quantity <= quantity", name="quantity"),
        sa.CheckConstraint("unit_cost >= 0", name="unit_cost"),
        sa.UniqueConstraint("order_id", "product_id", name="uq_purchase_order_lines_order_product"),
    )
    op.create_table(
        "purchase_order_payments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("purchase_orders.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("mode", sa.String(20), nullable=False),
        sa.Column("reference", sa.String(80), nullable=False, server_default=""),
        sa.Column("idempotency_key", sa.String(80), nullable=False),
        sa.Column("paid_on", sa.Date(), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("amount > 0", name="amount"),
        sa.UniqueConstraint("dealer_setup_id", "idempotency_key", name="uq_purchase_order_payments_dealer_key"),
    )
    op.create_table(
        "purchase_order_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("from_status", sa.String(32), nullable=False, server_default=""),
        sa.Column("to_status", sa.String(32), nullable=False),
        sa.Column("detail", sa.String(240), nullable=False, server_default=""),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.add_column("purchase_invoices", sa.Column("purchase_order_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_purchase_invoices_purchase_order",
        "purchase_invoices",
        "purchase_orders",
        ["purchase_order_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.add_column("purchase_lines", sa.Column("purchase_order_line_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_purchase_lines_purchase_order_line",
        "purchase_lines",
        "purchase_order_lines",
        ["purchase_order_line_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_table(
        "sales_orders",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("sales_bill_id", sa.Integer(), sa.ForeignKey("sales_bills.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("number", sa.String(20), nullable=False),
        sa.Column("idempotency_key", sa.String(80), nullable=False),
        sa.Column("customer_name", sa.String(120), nullable=False),
        sa.Column("phone", sa.String(10), nullable=False),
        sa.Column("email", sa.String(160), nullable=False, server_default=""),
        sa.Column("company_name", sa.String(160), nullable=False, server_default=""),
        sa.Column("customer_details", sa.String(400), nullable=False, server_default=""),
        sa.Column("segment", sa.String(20), nullable=False, server_default="Private"),
        sa.Column("ordered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fulfil_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("notes", sa.String(400), nullable=False, server_default=""),
        sa.Column("discount_percent", sa.Numeric(6, 2), nullable=False, server_default="0"),
        sa.Column("discount_reason", sa.String(40), nullable=False, server_default=""),
        sa.Column("taxable_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("gst_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("total_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("paid_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("dealer_setup_id", "number", name="uq_sales_orders_dealer_number"),
        sa.UniqueConstraint("dealer_setup_id", "idempotency_key", name="uq_sales_orders_dealer_key"),
        sa.UniqueConstraint("sales_bill_id", name="uq_sales_orders_bill"),
        sa.CheckConstraint(f"status IN ({_SO_STATUSES})", name="status"),
        sa.CheckConstraint("discount_percent >= 0 AND discount_percent <= 100", name="discount"),
        sa.CheckConstraint(
            "taxable_amount >= 0 AND gst_amount >= 0 AND total_amount >= 0 AND paid_amount >= 0 AND paid_amount <= total_amount",
            name="amounts",
        ),
    )
    op.create_table(
        "sales_order_lines",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("sales_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(14, 2), nullable=False),
        sa.Column("gst_rate", sa.Numeric(6, 2), nullable=False),
        sa.CheckConstraint("quantity > 0 AND unit_price > 0 AND gst_rate >= 0", name="quantity"),
        sa.UniqueConstraint("order_id", "product_id", name="uq_sales_order_lines_order_product"),
    )
    op.create_table(
        "sales_order_payments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("sales_orders.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("mode", sa.String(20), nullable=False),
        sa.Column("reference", sa.String(80), nullable=False, server_default=""),
        sa.Column("idempotency_key", sa.String(80), nullable=False),
        sa.Column("paid_on", sa.Date(), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("amount > 0", name="amount"),
        sa.UniqueConstraint("dealer_setup_id", "idempotency_key", name="uq_sales_order_payments_dealer_key"),
    )
    op.create_table(
        "sales_order_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("sales_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("from_status", sa.String(32), nullable=False, server_default=""),
        sa.Column("to_status", sa.String(32), nullable=False),
        sa.Column("detail", sa.String(240), nullable=False, server_default=""),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "sales_order_emails",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("sales_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("recipient", sa.String(160), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("error", sa.String(400), nullable=False, server_default=""),
        sa.Column("idempotency_key", sa.String(80), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("kind IN ('order_received')", name="kind"),
        sa.CheckConstraint("status IN ('sent', 'failed', 'unconfigured')", name="status"),
        sa.UniqueConstraint("dealer_setup_id", "idempotency_key", name="uq_sales_order_emails_dealer_key"),
    )
    op.create_table(
        "opening_stock_submissions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("location_id", sa.Integer(), sa.ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("idempotency_key", sa.String(80), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("value", sa.Numeric(14, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("quantity > 0 AND value >= 0", name="quantity"),
        sa.UniqueConstraint("dealer_setup_id", "idempotency_key", name="uq_opening_stock_submissions_dealer_key"),
    )
    op.execute("ALTER TABLE activity_log DROP CONSTRAINT IF EXISTS ck_activity_log_action")
    op.execute("ALTER TABLE activity_log ADD CONSTRAINT ck_activity_log_action CHECK (action IN (" + _NEW_ACTIONS + "))")


def downgrade() -> None:
    op.execute("ALTER TABLE activity_log DROP CONSTRAINT IF EXISTS ck_activity_log_action")
    op.execute("ALTER TABLE activity_log ADD CONSTRAINT ck_activity_log_action CHECK (action IN (" + _PREVIOUS_ACTIONS + "))")
    op.drop_table("opening_stock_submissions")
    op.drop_table("sales_order_emails")
    op.drop_table("sales_order_events")
    op.drop_table("sales_order_payments")
    op.drop_table("sales_order_lines")
    op.drop_table("sales_orders")
    op.drop_constraint("fk_purchase_lines_purchase_order_line", "purchase_lines", type_="foreignkey")
    op.drop_column("purchase_lines", "purchase_order_line_id")
    op.drop_constraint("fk_purchase_invoices_purchase_order", "purchase_invoices", type_="foreignkey")
    op.drop_column("purchase_invoices", "purchase_order_id")
    op.drop_table("purchase_order_events")
    op.drop_table("purchase_order_payments")
    op.drop_table("purchase_order_lines")
    op.drop_table("purchase_orders")
    op.drop_table("order_sequences")
