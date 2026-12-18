"""stored prices for each price-list version

Revision ID: d8f2a61c4b90
Revises: b7e4c19a02d8
Create Date: 2026-12-18 06:22:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d8f2a61c4b90"
down_revision: Union[str, Sequence[str], None] = "b7e4c19a02d8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "price_version_lines",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version_id", sa.Integer(), sa.ForeignKey("price_versions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("invoice_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("rsp_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("selling_price", sa.Numeric(12, 2), nullable=False),
        sa.UniqueConstraint("version_id", "product_id", name="uq_price_version_lines_version_product"),
        sa.CheckConstraint("invoice_price >= 0 AND rsp_price >= 0 AND selling_price >= 0", name="prices"),
    )
    # Current prices belong on the latest version. Earlier versions stay empty because those prices were not stored.
    op.execute(
        """
        INSERT INTO price_version_lines (version_id, product_id, invoice_price, rsp_price, selling_price)
        SELECT latest.id, products.id, products.invoice_price, products.rsp_price, products.selling_price
        FROM products
        JOIN (
            SELECT DISTINCT ON (brand_id) id, brand_id
            FROM price_versions
            ORDER BY brand_id, version DESC
        ) AS latest ON latest.brand_id = products.brand_id
        """
    )


def downgrade() -> None:
    op.drop_table("price_version_lines")
