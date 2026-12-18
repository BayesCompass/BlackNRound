"""customers, sales bills, payments, lost sales, and complaints

Revision ID: b7e4c19a02d8
Revises: e5c1a8d34f62
Create Date: 2026-12-18 06:10:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b7e4c19a02d8"
down_revision: Union[str, Sequence[str], None] = "e5c1a8d34f62"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_PREVIOUS_ACTIONS = (
    "'user.created', 'user.updated', 'user.deactivated', 'user.reactivated', "
    "'user.role_changed', 'user.locations_changed', 'user.password_reset', "
    "'discount.updated', 'auth.login', 'auth.logout', 'auth.login_failed', "
    "'business.updated', 'business.logo_added', 'business.logo_removed', "
    "'gst.updated', 'location.created', 'location.updated', 'location.removed', "
    "'supplier.created', 'supplier.updated', 'setup.completed', "
    "'product.created', 'product.prices_updated', 'product.discounts_updated', "
    "'product.scheme_created', 'product.gst_updated', 'product.services_updated', "
    "'inward.posted', 'inward.payment_recorded', 'inward.credit_note_recorded', 'inward.expense_added'"
)
_NEW_ACTIONS = (
    "'billing.posted', 'billing.lost_sale', 'complaint.created', 'complaint.updated'"
)


def upgrade() -> None:
    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("mobile", sa.String(10), nullable=False),
        sa.Column("segment", sa.String(20), nullable=False, server_default="Private"),
        sa.Column("gstin", sa.String(15), nullable=False, server_default=""),
        sa.Column("email", sa.String(160), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("dealer_setup_id", "mobile", name="uq_customers_dealer_mobile"),
        sa.CheckConstraint("segment IN ('Private', 'Taxi', 'Fleet', 'Two-wheeler')", name="segment"),
    )
    op.create_table(
        "vehicles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("vehicle_no", sa.String(20), nullable=False),
        sa.Column("reg_key", sa.String(20), nullable=False),
        sa.Column("model", sa.String(80), nullable=False, server_default=""),
        sa.Column("size", sa.String(32), nullable=False, server_default=""),
        sa.Column("odometer", sa.Integer()),
        sa.UniqueConstraint("customer_id", "reg_key", name="uq_vehicles_customer_reg"),
    )
    op.create_table(
        "sales_bills",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("number", sa.String(40), nullable=False),
        sa.Column("idempotency_key", sa.String(80), nullable=False),
        sa.Column("bill_date", sa.Date(), nullable=False),
        sa.Column("customer_name", sa.String(120), nullable=False),
        sa.Column("phone", sa.String(10), nullable=False),
        sa.Column("segment", sa.String(20), nullable=False),
        sa.Column("vehicle_no", sa.String(20), nullable=False, server_default=""),
        sa.Column("model", sa.String(80), nullable=False, server_default=""),
        sa.Column("odometer", sa.Integer()),
        sa.Column("customer_gstin", sa.String(15), nullable=False, server_default=""),
        sa.Column("email", sa.String(160), nullable=False, server_default=""),
        sa.Column("payment_mode", sa.String(12), nullable=False),
        sa.Column("discount_percent", sa.Numeric(6, 2), nullable=False, server_default="0"),
        sa.Column("discount_reason", sa.String(40), nullable=False, server_default=""),
        sa.Column("discount_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("offer_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("list_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("tyre_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("service_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("free_service_value", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("taxable_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("gst_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("total_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("paid_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("interstate", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("service_only", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("tyre_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tally_status", sa.String(12), nullable=False, server_default="Pending"),
        sa.Column("requirement_size", sa.String(32), nullable=False, server_default=""),
        sa.Column("requirement_qty", sa.Integer()),
        sa.Column("current_tyre", sa.String(40), nullable=False, server_default=""),
        sa.Column("condition", sa.String(20), nullable=False, server_default=""),
        sa.Column("usage", sa.String(40), nullable=False, server_default=""),
        sa.Column("wants", sa.String(40), nullable=False, server_default=""),
        sa.Column("posted_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("dealer_setup_id", "number", name="uq_sales_bills_dealer_number"),
        sa.UniqueConstraint("dealer_setup_id", "idempotency_key", name="uq_sales_bills_dealer_key"),
        sa.CheckConstraint("payment_mode IN ('Cash', 'UPI', 'Card')", name="payment_mode"),
        sa.CheckConstraint("segment IN ('Private', 'Taxi', 'Fleet', 'Two-wheeler')", name="segment"),
        sa.CheckConstraint("tally_status IN ('Pending', 'Synced')", name="tally_status"),
        sa.CheckConstraint("taxable_amount >= 0 AND gst_amount >= 0 AND total_amount >= 0", name="amounts"),
        sa.CheckConstraint("paid_amount >= 0", name="paid"),
        sa.CheckConstraint("discount_percent >= 0 AND discount_percent <= 100", name="discount"),
    )
    op.create_table(
        "sales_bill_lines",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("bill_id", sa.Integer(), sa.ForeignKey("sales_bills.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("brand_code", sa.String(8), nullable=False),
        sa.Column("brand_name", sa.String(40), nullable=False),
        sa.Column("size", sa.String(32), nullable=False),
        sa.Column("pattern", sa.String(40), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("list_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("rsp_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("price", sa.Numeric(12, 2), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("gst_rate", sa.Numeric(6, 2), nullable=False),
        sa.Column("hsn", sa.String(32), nullable=False),
        sa.CheckConstraint("quantity > 0", name="quantity"),
        sa.CheckConstraint("list_price >= 0 AND price >= 0 AND amount >= 0", name="money"),
    )
    op.create_table(
        "sales_bill_services",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("bill_id", sa.Integer(), sa.ForeignKey("sales_bills.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(40), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("rate", sa.Numeric(12, 2), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("free", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("free_reason", sa.String(40), nullable=False, server_default=""),
        sa.Column("gst_rate", sa.Numeric(6, 2), nullable=False),
        sa.Column("hsn", sa.String(32), nullable=False),
        sa.CheckConstraint("quantity > 0 AND rate >= 0 AND amount >= 0", name="money"),
    )
    op.create_table(
        "customer_payments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("bill_id", sa.Integer(), sa.ForeignKey("sales_bills.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("mode", sa.String(12), nullable=False),
        sa.Column("paid_on", sa.Date(), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("bill_id", name="uq_customer_payments_bill"),
        sa.CheckConstraint("amount > 0", name="amount"),
        sa.CheckConstraint("mode IN ('Cash', 'UPI', 'Card')", name="mode"),
    )
    op.create_table(
        "lost_sales",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("enquiry_id", sa.Integer(), sa.ForeignKey("enquiries.id", ondelete="SET NULL")),
        sa.Column("lost_on", sa.Date(), nullable=False),
        sa.Column("customer_name", sa.String(120), nullable=False),
        sa.Column("phone", sa.String(10), nullable=False),
        sa.Column("vehicle_no", sa.String(20), nullable=False, server_default=""),
        sa.Column("size", sa.String(32), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(40), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "reason IN ('Price too high', 'Size out of stock', 'Brand not stocked', 'Will come back', 'Bought elsewhere', 'Just enquiring')",
            name="reason",
        ),
        sa.CheckConstraint("quantity > 0", name="quantity"),
    )
    op.create_table(
        "complaints",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="SET NULL")),
        sa.Column("complained_on", sa.Date(), nullable=False),
        sa.Column("customer_name", sa.String(120), nullable=False),
        sa.Column("phone", sa.String(10), nullable=False),
        sa.Column("vehicle_no", sa.String(20), nullable=False, server_default=""),
        sa.Column("brand_code", sa.String(8), nullable=False),
        sa.Column("size", sa.String(32), nullable=False),
        sa.Column("reason", sa.String(40), nullable=False),
        sa.Column("note", sa.String(240), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="Open"),
        sa.Column("resolution", sa.Text(), nullable=False, server_default=""),
        sa.Column("resolved_on", sa.Date()),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "reason IN ('Cut or bulge', 'Early wear', 'Uneven wear', 'Puncture', 'Vibration', 'Noise', 'Defect', 'Other')",
            name="reason",
        ),
        sa.CheckConstraint("status IN ('Open', 'Sent to brand', 'Resolved')", name="status"),
    )
    op.create_table(
        "complaint_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("complaint_id", sa.Integer(), sa.ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("resolution", sa.Text(), nullable=False, server_default=""),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("status IN ('Open', 'Sent to brand', 'Resolved')", name="status"),
    )
    op.execute("ALTER TABLE activity_log DROP CONSTRAINT IF EXISTS ck_activity_log_action")
    op.execute(
        "ALTER TABLE activity_log ADD CONSTRAINT ck_activity_log_action CHECK (action IN ("
        + _PREVIOUS_ACTIONS
        + ", "
        + _NEW_ACTIONS
        + "))"
    )


def downgrade() -> None:
    op.execute("DELETE FROM activity_log WHERE action IN (" + _NEW_ACTIONS + ")")
    op.execute("ALTER TABLE activity_log DROP CONSTRAINT IF EXISTS ck_activity_log_action")
    op.execute(
        "ALTER TABLE activity_log ADD CONSTRAINT ck_activity_log_action CHECK (action IN (" + _PREVIOUS_ACTIONS + "))"
    )
    op.drop_table("complaint_events")
    op.drop_table("complaints")
    op.drop_table("lost_sales")
    op.drop_table("customer_payments")
    op.drop_table("sales_bill_services")
    op.drop_table("sales_bill_lines")
    op.drop_table("sales_bills")
    op.drop_table("vehicles")
    op.drop_table("customers")
