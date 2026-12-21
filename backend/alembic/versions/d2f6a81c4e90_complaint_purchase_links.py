"""Link complaints to the sold invoice and tyre line.

Revision ID: d2f6a81c4e90
Revises: c9e4b17a60d2
Create Date: 2026-12-21

Existing complaints stay valid with null purchase references. This revision
does not change invoice amounts, bill lines, stock movements, or GST.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d2f6a81c4e90"
down_revision: str | None = "c9e4b17a60d2"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("complaints", sa.Column("sales_bill_id", sa.Integer(), nullable=True))
    op.add_column("complaints", sa.Column("sales_bill_line_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_complaints_sales_bill_id_sales_bills",
        "complaints",
        "sales_bills",
        ["sales_bill_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_complaints_sales_bill_line_id_sales_bill_lines",
        "complaints",
        "sales_bill_lines",
        ["sales_bill_line_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index("ix_complaints_sales_bill_id", "complaints", ["sales_bill_id"])
    op.create_index("ix_complaints_sales_bill_line_id", "complaints", ["sales_bill_line_id"])


def downgrade() -> None:
    op.drop_index("ix_complaints_sales_bill_line_id", table_name="complaints")
    op.drop_index("ix_complaints_sales_bill_id", table_name="complaints")
    op.drop_constraint("fk_complaints_sales_bill_line_id_sales_bill_lines", "complaints", type_="foreignkey")
    op.drop_constraint("fk_complaints_sales_bill_id_sales_bills", "complaints", type_="foreignkey")
    op.drop_column("complaints", "sales_bill_line_id")
    op.drop_column("complaints", "sales_bill_id")
