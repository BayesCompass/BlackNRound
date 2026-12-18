"""analytics call logs and date indexes

Revision ID: d7a1c4e82b90
Revises: c6d4e8a19b20
Create Date: 2026-12-18 10:20:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d7a1c4e82b90"
down_revision: Union[str, Sequence[str], None] = "c6d4e8a19b20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "analytics_call_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("call_key", sa.String(length=80), nullable=False),
        sa.Column("outcome", sa.String(length=20), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("logged_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("dealer_setup_id", "call_key", name="uq_analytics_call_logs_dealer_key"),
        sa.CheckConstraint(
            "outcome IN ('Booked visit', 'Interested', 'Not now', 'No answer')",
            name="ck_analytics_call_logs_outcome",
        ),
    )
    op.create_index("ix_sales_bills_dealer_bill_date", "sales_bills", ["dealer_setup_id", "bill_date"])
    op.create_index("ix_stock_movements_dealer_occurred", "stock_movements", ["dealer_setup_id", "occurred_on"])
    op.create_index("ix_lost_sales_dealer_lost_on", "lost_sales", ["dealer_setup_id", "lost_on"])
    op.create_index("ix_complaints_dealer_complained_on", "complaints", ["dealer_setup_id", "complained_on"])
    op.create_index("ix_purchase_invoices_dealer_invoice_date", "purchase_invoices", ["dealer_setup_id", "invoice_date"])


def downgrade() -> None:
    op.drop_index("ix_purchase_invoices_dealer_invoice_date", table_name="purchase_invoices")
    op.drop_index("ix_complaints_dealer_complained_on", table_name="complaints")
    op.drop_index("ix_lost_sales_dealer_lost_on", table_name="lost_sales")
    op.drop_index("ix_stock_movements_dealer_occurred", table_name="stock_movements")
    op.drop_index("ix_sales_bills_dealer_bill_date", table_name="sales_bills")
    op.drop_table("analytics_call_logs")
