"""store bill prefix, next number, and footer note

Revision ID: c6d4e8a19b20
Revises: b5e1c8a04d72
Create Date: 2026-12-18 09:50:00.000000

"""

from datetime import date
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c6d4e8a19b20"
down_revision: Union[str, Sequence[str], None] = "b5e1c8a04d72"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_PREVIOUS_ACTIONS = (
    "'user.created', 'user.updated', 'user.deactivated', 'user.reactivated', "
    "'user.role_changed', 'user.locations_changed', 'user.password_reset', 'discount.updated', "
    "'auth.login', 'auth.logout', 'auth.login_failed', "
    "'business.updated', 'business.logo_added', 'business.logo_removed', 'gst.updated', "
    "'location.created', 'location.updated', 'location.removed', "
    "'supplier.created', 'supplier.updated', 'setup.completed', "
    "'product.created', 'product.prices_updated', 'product.discounts_updated', "
    "'product.scheme_created', 'product.gst_updated', 'product.services_updated', "
    "'inward.posted', 'inward.payment_recorded', 'inward.credit_note_recorded', 'inward.expense_added', "
    "'billing.posted', 'billing.lost_sale', 'complaint.created', 'complaint.updated', "
    "'opening.posted', 'purchase_order.created', 'purchase_order.updated', 'purchase_order.payment', "
    "'sales_order.created', 'sales_order.updated', 'sales_order.payment', 'sales_order.emailed', 'sales_order.billed'"
)
_NEW_ACTIONS = _PREVIOUS_ACTIONS + ", 'billing.rules_updated'"


def _prefix(today: date) -> str:
    start = today.year if today.month >= 4 else today.year - 1
    return f"INV/{str(start)[2:]}-{str(start + 1)[2:]}/"


def upgrade() -> None:
    prefix = _prefix(date.today())
    op.add_column("business_profiles", sa.Column("bill_prefix", sa.String(24), nullable=False, server_default=prefix))
    op.add_column("business_profiles", sa.Column("next_bill_number", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("business_profiles", sa.Column("bill_footer", sa.String(240), nullable=False, server_default=""))
    op.add_column("sales_bills", sa.Column("footer_note", sa.String(240), nullable=False, server_default=""))
    op.create_check_constraint("next_bill_number", "business_profiles", "next_bill_number >= 1")
    op.execute(
        """
        UPDATE business_profiles AS profile
        SET next_bill_number = COALESCE((
            SELECT COUNT(*) + 1
            FROM sales_bills
            WHERE sales_bills.dealer_setup_id = profile.dealer_setup_id
        ), 1)
        """
    )
    op.execute("ALTER TABLE activity_log DROP CONSTRAINT IF EXISTS ck_activity_log_action")
    op.execute("ALTER TABLE activity_log ADD CONSTRAINT ck_activity_log_action CHECK (action IN (" + _NEW_ACTIONS + "))")


def downgrade() -> None:
    op.execute("DELETE FROM activity_log WHERE action = 'billing.rules_updated'")
    op.execute("ALTER TABLE activity_log DROP CONSTRAINT IF EXISTS ck_activity_log_action")
    op.execute("ALTER TABLE activity_log ADD CONSTRAINT ck_activity_log_action CHECK (action IN (" + _PREVIOUS_ACTIONS + "))")
    op.drop_constraint("next_bill_number", "business_profiles", type_="check")
    op.drop_column("sales_bills", "footer_note")
    op.drop_column("business_profiles", "bill_footer")
    op.drop_column("business_profiles", "next_bill_number")
    op.drop_column("business_profiles", "bill_prefix")
