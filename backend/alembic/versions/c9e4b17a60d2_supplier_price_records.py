"""Add supplier_price_records for manufacturer reference prices.

Revision ID: c9e4b17a60d2
Revises: a1c4e82b91d7
Create Date: 2026-12-18

This revision creates the supplier-price table only. It does not import
products or prices, and it does not change product price columns, Price Lists,
or supplier companies.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c9e4b17a60d2"
down_revision: str | None = "a1c4e82b91d7"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "supplier_price_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("brand_id", sa.Integer(), nullable=False),
        sa.Column("manufacturer_brand", sa.String(length=40), nullable=False),
        sa.Column("price_role", sa.String(length=16), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("basic_dealer_price", sa.Numeric(12, 2), nullable=True),
        sa.Column("rsp_price", sa.Numeric(12, 2), nullable=True),
        sa.Column("mrp", sa.Numeric(12, 2), nullable=True),
        sa.Column("invoice_price", sa.Numeric(12, 2), nullable=True),
        sa.Column("gst_amount", sa.Numeric(12, 2), nullable=True),
        sa.Column("source_item_code", sa.String(length=32), nullable=True),
        sa.Column("source_filename", sa.String(length=160), nullable=False),
        sa.Column("source_ref", sa.String(length=80), nullable=True),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("import_batch", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(["dealer_setup_id"], ["dealer_setups.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["brand_id"], ["catalogue_brands.id"], ondelete="RESTRICT"),
        sa.CheckConstraint("price_role IN ('current', 'historical')", name="ck_supplier_price_role"),
        sa.CheckConstraint(
            "price_role <> 'current' OR (effective_from IS NOT NULL AND effective_to IS NULL)",
            name="ck_supplier_price_current_dates",
        ),
        sa.CheckConstraint(
            "price_role <> 'historical' OR effective_to IS NOT NULL",
            name="ck_supplier_price_historical_dates",
        ),
        sa.CheckConstraint(
            "(basic_dealer_price IS NULL OR basic_dealer_price >= 0) "
            "AND (rsp_price IS NULL OR rsp_price >= 0) "
            "AND (mrp IS NULL OR mrp >= 0) "
            "AND (invoice_price IS NULL OR invoice_price >= 0) "
            "AND (gst_amount IS NULL OR gst_amount >= 0)",
            name="ck_supplier_price_amounts",
        ),
    )
    op.create_index(
        "uq_supplier_price_current_period",
        "supplier_price_records",
        ["dealer_setup_id", "product_id", "effective_from"],
        unique=True,
        postgresql_where=sa.text("price_role = 'current'"),
    )
    op.create_index(
        "uq_supplier_price_one_open_current",
        "supplier_price_records",
        ["dealer_setup_id", "product_id"],
        unique=True,
        postgresql_where=sa.text("price_role = 'current' AND effective_to IS NULL"),
    )
    op.create_index(
        "uq_supplier_price_historical_period",
        "supplier_price_records",
        ["dealer_setup_id", "product_id", "effective_to"],
        unique=True,
        postgresql_where=sa.text("price_role = 'historical'"),
    )


def downgrade() -> None:
    op.drop_index("uq_supplier_price_historical_period", table_name="supplier_price_records")
    op.drop_index("uq_supplier_price_one_open_current", table_name="supplier_price_records")
    op.drop_index("uq_supplier_price_current_period", table_name="supplier_price_records")
    op.drop_table("supplier_price_records")
