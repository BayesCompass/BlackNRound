"""shared stock lots and inward invoices

Revision ID: e5c1a8d34f62
Revises: c3f8a91e4b20
Create Date: 2026-12-16 14:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e5c1a8d34f62"
down_revision: Union[str, Sequence[str], None] = "c3f8a91e4b20"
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
    "'product.scheme_created', 'product.gst_updated', 'product.services_updated'"
)
_INWARD_ACTIONS = (
    "'inward.posted', 'inward.payment_recorded', 'inward.credit_note_recorded', 'inward.expense_added'"
)


def upgrade() -> None:
    op.create_table(
        "purchase_invoices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("supplier_id", sa.Integer(), sa.ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("invoice_number", sa.String(80), nullable=False),
        sa.Column("invoice_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("brand_code", sa.String(8), nullable=False),
        sa.Column("location_id", sa.Integer(), sa.ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("taxable_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("gst_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("total_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("paid_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("paid_on", sa.Date()),
        sa.Column("cash_discount_percent", sa.Numeric(6, 2), nullable=False, server_default="0"),
        sa.Column("interstate", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("posted_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("taxable_amount >= 0 AND gst_amount >= 0 AND total_amount >= 0", name="amounts"),
        sa.CheckConstraint("paid_amount >= 0 AND paid_amount <= total_amount + 1", name="paid"),
        sa.CheckConstraint("cash_discount_percent >= 0 AND cash_discount_percent <= 100", name="cash_discount"),
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_purchase_invoices_supplier_number "
        "ON purchase_invoices (dealer_setup_id, supplier_id, lower(invoice_number))"
    )
    op.create_table(
        "purchase_lines",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("purchase_invoices.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("location_id", sa.Integer(), sa.ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("description", sa.String(200), nullable=False, server_default=""),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("rate", sa.Numeric(14, 2), nullable=False),
        sa.Column("trade_percent", sa.Numeric(6, 2), nullable=False, server_default="0"),
        sa.Column("gst_rate", sa.Numeric(6, 2), nullable=False),
        sa.Column("taxable_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("unit_cost", sa.Numeric(14, 2), nullable=False),
        sa.Column("dot", sa.String(16), nullable=False, server_default=""),
        sa.CheckConstraint("quantity > 0", name="quantity"),
        sa.CheckConstraint("rate >= 0 AND trade_percent >= 0 AND trade_percent <= 100", name="rate"),
        sa.CheckConstraint("taxable_amount >= 0 AND unit_cost >= 0 AND gst_rate >= 0", name="money"),
    )
    op.create_table(
        "stock_lots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("location_id", sa.Integer(), sa.ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("purchase_line_id", sa.Integer(), sa.ForeignKey("purchase_lines.id", ondelete="RESTRICT"), unique=True),
        sa.Column("quantity_received", sa.Integer(), nullable=False),
        sa.Column("quantity_unsold", sa.Integer(), nullable=False),
        sa.Column("unit_cost", sa.Numeric(14, 2), nullable=False),
        sa.Column("dot", sa.String(16), nullable=False, server_default=""),
        sa.Column("received_on", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("source IN ('purchase', 'opening')", name="source"),
        sa.CheckConstraint("quantity_received > 0 AND quantity_unsold >= 0 AND quantity_unsold <= quantity_received", name="quantity"),
        sa.CheckConstraint("unit_cost >= 0", name="unit_cost"),
        sa.CheckConstraint(
            "(source = 'purchase' AND purchase_line_id IS NOT NULL) OR (source = 'opening' AND purchase_line_id IS NULL)",
            name="source_link",
        ),
    )
    op.create_index("ix_stock_lots_product_location", "stock_lots", ["product_id", "location_id"])
    op.create_table(
        "stock_movements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("lot_id", sa.Integer(), sa.ForeignKey("stock_lots.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("location_id", sa.Integer(), sa.ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("purchase_line_id", sa.Integer(), sa.ForeignKey("purchase_lines.id", ondelete="RESTRICT")),
        sa.Column("occurred_on", sa.Date(), nullable=False),
        sa.Column("note", sa.String(200), nullable=False, server_default=""),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("kind IN ('receipt', 'opening', 'sale', 'transfer_out', 'transfer_in')", name="kind"),
    )
    op.create_table(
        "supplier_payments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("invoice_id", sa.Integer(), sa.ForeignKey("purchase_invoices.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("mode", sa.String(20), nullable=False),
        sa.Column("reference", sa.String(80), nullable=False, server_default=""),
        sa.Column("paid_on", sa.Date(), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("amount > 0", name="amount"),
        sa.CheckConstraint("mode IN ('Cash', 'UPI', 'Card', 'Bank transfer', 'Cheque', 'Credit note')", name="mode"),
    )
    op.create_table(
        "supplier_credit_notes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("supplier_id", sa.Integer(), sa.ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("purchase_invoice_id", sa.Integer(), sa.ForeignKey("purchase_invoices.id", ondelete="RESTRICT")),
        sa.Column("scheme_id", sa.Integer(), sa.ForeignKey("schemes.id", ondelete="RESTRICT")),
        sa.Column("reference", sa.String(80), nullable=False, server_default=""),
        sa.Column("reason", sa.String(80), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("taxable_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("gst_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("adjustment", sa.String(20), nullable=False),
        sa.Column("note_date", sa.Date(), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("amount > 0 AND taxable_amount >= 0 AND gst_amount >= 0", name="amount"),
        sa.CheckConstraint("adjustment IN ('Against invoice', 'On account')", name="adjustment"),
    )
    op.create_table(
        "cash_expenses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("head", sa.String(40), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("note", sa.String(200), nullable=False, server_default=""),
        sa.Column("spent_on", sa.Date(), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("amount > 0", name="amount"),
        sa.CheckConstraint(
            "head IN ('Staff tea & food', 'Fuel & conveyance', 'Loading & freight', 'Shop upkeep', 'Staff advance', 'Other')",
            name="head",
        ),
    )
    op.execute("ALTER TABLE activity_log DROP CONSTRAINT IF EXISTS ck_activity_log_action")
    op.execute(
        "ALTER TABLE activity_log ADD CONSTRAINT ck_activity_log_action CHECK (action IN ("
        + _PREVIOUS_ACTIONS
        + ", "
        + _INWARD_ACTIONS
        + "))"
    )


def downgrade() -> None:
    op.execute("DELETE FROM activity_log WHERE action IN (" + _INWARD_ACTIONS + ")")
    op.execute("ALTER TABLE activity_log DROP CONSTRAINT IF EXISTS ck_activity_log_action")
    op.execute(
        "ALTER TABLE activity_log ADD CONSTRAINT ck_activity_log_action CHECK (action IN (" + _PREVIOUS_ACTIONS + "))"
    )
    op.drop_table("cash_expenses")
    op.drop_table("supplier_credit_notes")
    op.drop_table("supplier_payments")
    op.drop_table("stock_movements")
    op.drop_index("ix_stock_lots_product_location", table_name="stock_lots")
    op.drop_table("stock_lots")
    op.drop_table("purchase_lines")
    op.execute("DROP INDEX IF EXISTS uq_purchase_invoices_supplier_number")
    op.drop_table("purchase_invoices")
