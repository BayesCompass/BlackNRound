"""allow a pending customer-order email attempt

Revision ID: f3c8a71d4e20
Revises: e4b7c19a08d1
Create Date: 2026-12-18 08:20:00.000000

"""

from typing import Sequence, Union

from alembic import op


revision: str = "f3c8a71d4e20"
down_revision: Union[str, Sequence[str], None] = "e4b7c19a08d1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("status", "sales_order_emails", type_="check")
    op.create_check_constraint(
        "status",
        "sales_order_emails",
        "status IN ('pending', 'sent', 'failed', 'unconfigured')",
    )


def downgrade() -> None:
    op.execute("UPDATE sales_order_emails SET status = 'failed', error = 'The send was not confirmed.' WHERE status = 'pending'")
    op.drop_constraint("status", "sales_order_emails", type_="check")
    op.create_check_constraint(
        "status",
        "sales_order_emails",
        "status IN ('sent', 'failed', 'unconfigured')",
    )
