"""product catalogue, prices, discounts, schemes, and service rates

Revision ID: c3f8a91e4b20
Revises: a91c4e2b7d33
Create Date: 2026-12-16 11:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "c3f8a91e4b20"
down_revision: Union[str, Sequence[str], None] = "a91c4e2b7d33"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "gst_categories",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code", sa.String(16), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("hsn", sa.String(32), nullable=False),
        sa.Column("rate", sa.Numeric(5, 2), nullable=False),
        sa.Column("effective_from", sa.String(80), nullable=False, server_default="22 Sep 2025"),
        sa.Column("is_service", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("dealer_setup_id", "code", name="uq_gst_categories_dealer_code"),
        sa.CheckConstraint("rate >= 0 AND rate <= 40", name="rate"),
    )
    op.create_table(
        "gst_rate_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("category_id", sa.Integer(), sa.ForeignKey("gst_categories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("hsn", sa.String(32), nullable=False),
        sa.Column("rate", sa.Numeric(5, 2), nullable=False),
        sa.Column("effective_from", sa.String(80), nullable=False),
        sa.Column("replaced_on", sa.Date(), nullable=False),
    )
    op.create_table(
        "catalogue_brands",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code", sa.String(8), nullable=False),
        sa.Column("name", sa.String(40), nullable=False),
        sa.Column("color", sa.String(16), nullable=False),
        sa.Column("tread", sa.String(80), nullable=False, server_default=""),
        sa.Column("warranty_years", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("claimed_km", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("line_name", sa.String(80), nullable=False, server_default=""),
        sa.UniqueConstraint("dealer_setup_id", "code", name="uq_catalogue_brands_dealer_code"),
    )
    op.create_table(
        "tyre_sizes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("label", sa.String(32), nullable=False),
        sa.Column("required_load", sa.Integer(), nullable=False),
        sa.Column("required_speed", sa.String(2), nullable=False),
        sa.UniqueConstraint("dealer_setup_id", "label", name="uq_tyre_sizes_dealer_label"),
    )
    op.create_table(
        "products",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("catalogue_brands.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("size_id", sa.Integer(), sa.ForeignKey("tyre_sizes.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("pattern", sa.String(40), nullable=False),
        sa.Column("pattern_key", sa.String(40), nullable=False),
        sa.Column("load_index", sa.Integer(), nullable=False),
        sa.Column("speed_rating", sa.String(2), nullable=False),
        sa.Column("gst_code", sa.String(16), nullable=False),
        sa.Column("invoice_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("rsp_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("selling_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("incentive", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("incentive_on_bill", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("added_by_shop", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("dealer_setup_id", "brand_id", "size_id", "pattern_key", name="uq_products_identity"),
        sa.CheckConstraint("load_index > 0", name="load_index"),
        sa.CheckConstraint("invoice_price >= 0 AND rsp_price >= 0 AND selling_price >= 0", name="prices"),
        sa.CheckConstraint("incentive >= 0", name="incentive"),
    )
    op.create_table(
        "brand_discounts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("catalogue_brands.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(8), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("mode", sa.String(8), nullable=False),
        sa.Column("value", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("unit", sa.String(16), nullable=False),
        sa.Column("applies_to", sa.String(80), nullable=False, server_default="All SKUs"),
        sa.Column("condition", sa.String(160), nullable=False, server_default=""),
        sa.Column("get_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("starts_on", sa.Date(), nullable=True),
        sa.Column("ends_on", sa.Date(), nullable=True),
        sa.CheckConstraint("value >= 0", name="value"),
    )
    op.create_table(
        "price_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("catalogue_brands.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("effective_on", sa.Date(), nullable=False),
        sa.Column("file_name", sa.String(160), nullable=False, server_default="Entered in the shop"),
        sa.Column("approved_by", sa.String(120), nullable=False, server_default=""),
        sa.UniqueConstraint("brand_id", "version", name="uq_price_versions_brand_version"),
    )
    op.create_table(
        "schemes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("catalogue_brands.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("ends_on", sa.Date(), nullable=False),
        sa.Column("target_type", sa.String(16), nullable=False),
        sa.Column("target", sa.Numeric(14, 2), nullable=False),
        sa.Column("benefit_type", sa.String(16), nullable=False),
        sa.Column("benefit_value", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("gift", sa.String(80), nullable=False, server_default=""),
        sa.Column("last_year_achieved", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("received", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("target >= 0 AND benefit_value >= 0 AND received >= 0", name="amounts"),
    )
    op.create_table(
        "service_prices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(40), nullable=False),
        sa.Column("unit", sa.String(20), nullable=False),
        sa.Column("by_class", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("flat_price", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("hatch", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("sedan", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("muv", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("suv", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.UniqueConstraint("dealer_setup_id", "name", name="uq_service_prices_dealer_name"),
    )
    op.create_table(
        "free_service_rules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("min_tyres", sa.Integer(), nullable=False, server_default="4"),
        sa.Column("follow_up_days", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("services", postgresql.ARRAY(sa.String(40)), nullable=False, server_default=sa.text("'{}'")),
        sa.UniqueConstraint("dealer_setup_id", name="uq_free_service_rules_dealer"),
    )
    op.execute("ALTER TABLE activity_log DROP CONSTRAINT IF EXISTS ck_activity_log_action")
    op.execute(
        "ALTER TABLE activity_log ADD CONSTRAINT ck_activity_log_action CHECK (action IN ("
        "'user.created', 'user.updated', 'user.deactivated', 'user.reactivated', "
        "'user.role_changed', 'user.locations_changed', 'user.password_reset', "
        "'discount.updated', 'auth.login', 'auth.logout', 'auth.login_failed', "
        "'business.updated', 'business.logo_added', 'business.logo_removed', "
        "'gst.updated', 'location.created', 'location.updated', 'location.removed', "
        "'supplier.created', 'supplier.updated', 'setup.completed', "
        "'product.created', 'product.prices_updated', 'product.discounts_updated', "
        "'product.scheme_created', 'product.gst_updated', 'product.services_updated'"
        "))"
    )


def downgrade() -> None:
    op.execute(
        "DELETE FROM activity_log WHERE action IN ("
        "'product.created', 'product.prices_updated', 'product.discounts_updated', "
        "'product.scheme_created', 'product.gst_updated', 'product.services_updated'"
        ")"
    )
    op.execute("ALTER TABLE activity_log DROP CONSTRAINT IF EXISTS ck_activity_log_action")
    op.execute(
        "ALTER TABLE activity_log ADD CONSTRAINT ck_activity_log_action CHECK (action IN ("
        "'user.created', 'user.updated', 'user.deactivated', 'user.reactivated', "
        "'user.role_changed', 'user.locations_changed', 'user.password_reset', "
        "'discount.updated', 'auth.login', 'auth.logout', 'auth.login_failed', "
        "'business.updated', 'business.logo_added', 'business.logo_removed', "
        "'gst.updated', 'location.created', 'location.updated', 'location.removed', "
        "'supplier.created', 'supplier.updated', 'setup.completed'"
        "))"
    )
    op.drop_table("free_service_rules")
    op.drop_table("service_prices")
    op.drop_table("schemes")
    op.drop_table("price_versions")
    op.drop_table("brand_discounts")
    op.drop_table("products")
    op.drop_table("tyre_sizes")
    op.drop_table("catalogue_brands")
    op.drop_table("gst_rate_history")
    op.drop_table("gst_categories")
