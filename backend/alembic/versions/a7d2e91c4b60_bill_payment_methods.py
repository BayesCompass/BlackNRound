"""allow bank transfer and cheque on customer bills

Revision ID: a7d2e91c4b60
Revises: f3c8a71d4e20
Create Date: 2026-12-18 09:10:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a7d2e91c4b60"
down_revision: Union[str, Sequence[str], None] = "f3c8a71d4e20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_NEW = "('Cash', 'UPI', 'Card', 'Bank transfer', 'Cheque')"
_OLD = "('Cash', 'UPI', 'Card')"


def upgrade() -> None:
    op.drop_constraint("payment_mode", "sales_bills", type_="check")
    op.drop_constraint("mode", "customer_payments", type_="check")
    op.alter_column("sales_bills", "payment_mode", existing_type=sa.String(12), type_=sa.String(20), existing_nullable=False)
    op.alter_column("customer_payments", "mode", existing_type=sa.String(12), type_=sa.String(20), existing_nullable=False)
    op.create_check_constraint("payment_mode", "sales_bills", f"payment_mode IN {_NEW}")
    op.create_check_constraint("mode", "customer_payments", f"mode IN {_NEW}")


def downgrade() -> None:
    op.drop_constraint("payment_mode", "sales_bills", type_="check")
    op.drop_constraint("mode", "customer_payments", type_="check")
    op.alter_column("sales_bills", "payment_mode", existing_type=sa.String(20), type_=sa.String(12), existing_nullable=False)
    op.alter_column("customer_payments", "mode", existing_type=sa.String(20), type_=sa.String(12), existing_nullable=False)
    op.create_check_constraint("payment_mode", "sales_bills", f"payment_mode IN {_OLD}")
    op.create_check_constraint("mode", "customer_payments", f"mode IN {_OLD}")
