"""keep one recurring expense name per workshop

Revision ID: b5e1c8a04d72
Revises: a7d2e91c4b60
Create Date: 2026-12-18 09:40:00.000000

"""

from typing import Sequence, Union

from alembic import op


revision: str = "b5e1c8a04d72"
down_revision: Union[str, Sequence[str], None] = "a7d2e91c4b60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE UNIQUE INDEX uq_recurring_expenses_dealer_lower_name
        ON recurring_expenses (dealer_setup_id, lower(name))
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_recurring_expenses_dealer_lower_name")
