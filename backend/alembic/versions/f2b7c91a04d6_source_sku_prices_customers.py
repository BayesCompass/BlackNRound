"""source SKU, separate reference prices, and nullable customer mobile

Revision ID: f2b7c91a04d6
Revises: e8b2c71a04d9
Create Date: 2026-12-18 12:10:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f2b7c91a04d6"
down_revision: Union[str, Sequence[str], None] = "e8b2c71a04d9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_PRICE_CHECK = (
    "(invoice_price IS NULL OR invoice_price >= 0) AND (rsp_price IS NULL OR rsp_price >= 0) "
    "AND (selling_price IS NULL OR selling_price >= 0) AND (basic_dealer_price IS NULL OR basic_dealer_price >= 0) "
    "AND (mrp IS NULL OR mrp >= 0)"
)
_OLD_PRICE_CHECK = "invoice_price >= 0 AND rsp_price >= 0 AND selling_price >= 0"
_SEGMENTS = "segment IN ('Private', 'Taxi', 'Fleet', 'Corporate', 'Two-wheeler')"
_OLD_SEGMENTS = "segment IN ('Private', 'Taxi', 'Fleet', 'Two-wheeler')"


def upgrade() -> None:
    op.add_column("products", sa.Column("sku", sa.String(32), nullable=True))
    op.add_column("products", sa.Column("hsn", sa.String(32), nullable=True))
    op.add_column("products", sa.Column("extra_load", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("products", sa.Column("basic_dealer_price", sa.Numeric(12, 2), nullable=True))
    op.add_column("products", sa.Column("mrp", sa.Numeric(12, 2), nullable=True))
    op.alter_column("products", "invoice_price", existing_type=sa.Numeric(12, 2), nullable=True)
    op.alter_column("products", "rsp_price", existing_type=sa.Numeric(12, 2), nullable=True)
    op.alter_column("products", "selling_price", existing_type=sa.Numeric(12, 2), nullable=True)
    op.drop_constraint("prices", "products", type_="check")
    op.create_check_constraint("prices", "products", _PRICE_CHECK)
    op.create_unique_constraint("uq_products_dealer_sku", "products", ["dealer_setup_id", "sku"])

    op.add_column("price_version_lines", sa.Column("basic_dealer_price", sa.Numeric(12, 2), nullable=True))
    op.add_column("price_version_lines", sa.Column("mrp", sa.Numeric(12, 2), nullable=True))
    op.alter_column("price_version_lines", "invoice_price", existing_type=sa.Numeric(12, 2), nullable=True)
    op.alter_column("price_version_lines", "rsp_price", existing_type=sa.Numeric(12, 2), nullable=True)
    op.alter_column("price_version_lines", "selling_price", existing_type=sa.Numeric(12, 2), nullable=True)
    op.drop_constraint("prices", "price_version_lines", type_="check")
    op.create_check_constraint("prices", "price_version_lines", _PRICE_CHECK)

    op.alter_column("customers", "mobile", existing_type=sa.String(10), nullable=True)
    op.add_column("customers", sa.Column("source_customer_id", sa.String(32), nullable=True))
    op.add_column("customers", sa.Column("needs_review", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_unique_constraint("uq_customers_dealer_source_id", "customers", ["dealer_setup_id", "source_customer_id"])
    op.drop_constraint("segment", "customers", type_="check")
    op.create_check_constraint("segment", "customers", _SEGMENTS)

    op.add_column("vehicles", sa.Column("needs_review", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.alter_column("sales_bills", "phone", existing_type=sa.String(10), nullable=True)
    op.drop_constraint("segment", "sales_bills", type_="check")
    op.create_check_constraint("segment", "sales_bills", _SEGMENTS)
    op.alter_column("sales_bill_lines", "rsp_price", existing_type=sa.Numeric(12, 2), nullable=True)

    op.execute("UPDATE gst_categories SET hsn = '40111010' WHERE code = 'car' AND hsn = '4011 10'")
    op.execute(
        """
        INSERT INTO catalogue_brands (dealer_setup_id, code, name, color, tread, warranty_years, claimed_km, line_name)
        SELECT dealer_setups.id, brand.code, brand.name, brand.color, '', 0, 0, ''
        FROM dealer_setups
        CROSS JOIN (VALUES ('MIC', 'Michelin', '#27509b'), ('HK', 'Hankook', '#e31c23')) AS brand(code, name, color)
        WHERE NOT EXISTS (
            SELECT 1 FROM catalogue_brands
            WHERE catalogue_brands.dealer_setup_id = dealer_setups.id AND catalogue_brands.code = brand.code
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM catalogue_brands WHERE code IN ('MIC', 'HK')")
    op.execute("UPDATE gst_categories SET hsn = '4011 10' WHERE code = 'car' AND hsn = '40111010'")
    op.alter_column("sales_bill_lines", "rsp_price", existing_type=sa.Numeric(12, 2), nullable=False)
    op.drop_constraint("segment", "sales_bills", type_="check")
    op.create_check_constraint("segment", "sales_bills", _OLD_SEGMENTS)
    op.alter_column("sales_bills", "phone", existing_type=sa.String(10), nullable=False)
    op.drop_column("vehicles", "needs_review")
    op.drop_constraint("segment", "customers", type_="check")
    op.create_check_constraint("segment", "customers", _OLD_SEGMENTS)
    op.drop_constraint("uq_customers_dealer_source_id", "customers", type_="unique")
    op.drop_column("customers", "needs_review")
    op.drop_column("customers", "source_customer_id")
    op.alter_column("customers", "mobile", existing_type=sa.String(10), nullable=False)
    op.drop_constraint("prices", "price_version_lines", type_="check")
    op.create_check_constraint("prices", "price_version_lines", _OLD_PRICE_CHECK)
    op.alter_column("price_version_lines", "selling_price", existing_type=sa.Numeric(12, 2), nullable=False)
    op.alter_column("price_version_lines", "rsp_price", existing_type=sa.Numeric(12, 2), nullable=False)
    op.alter_column("price_version_lines", "invoice_price", existing_type=sa.Numeric(12, 2), nullable=False)
    op.drop_column("price_version_lines", "mrp")
    op.drop_column("price_version_lines", "basic_dealer_price")
    op.drop_constraint("uq_products_dealer_sku", "products", type_="unique")
    op.drop_constraint("prices", "products", type_="check")
    op.create_check_constraint("prices", "products", _OLD_PRICE_CHECK)
    op.alter_column("products", "selling_price", existing_type=sa.Numeric(12, 2), nullable=False)
    op.alter_column("products", "rsp_price", existing_type=sa.Numeric(12, 2), nullable=False)
    op.alter_column("products", "invoice_price", existing_type=sa.Numeric(12, 2), nullable=False)
    op.drop_column("products", "mrp")
    op.drop_column("products", "basic_dealer_price")
    op.drop_column("products", "extra_load")
    op.drop_column("products", "hsn")
    op.drop_column("products", "sku")
