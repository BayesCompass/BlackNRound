"""Allow orders, complaints, lost sales and enquiries to omit a mobile number.

Revision ID: a1c4e82b91d7
Revises: f2b7c91a04d6
Create Date: 2026-12-18

Existing customers may have no mobile. These records must be able to store
that absence. This revision only drops NOT NULL. It does not clear or invent
phone numbers, and it does not import business data.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a1c4e82b91d7"
down_revision: str | None = "f2b7c91a04d6"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("sales_orders", "phone", existing_type=sa.String(length=10), nullable=True)
    op.alter_column("complaints", "phone", existing_type=sa.String(length=10), nullable=True)
    op.alter_column("lost_sales", "phone", existing_type=sa.String(length=10), nullable=True)
    op.alter_column("enquiries", "mobile", existing_type=sa.String(length=10), nullable=True)


def downgrade() -> None:
    op.alter_column("enquiries", "mobile", existing_type=sa.String(length=10), nullable=False)
    op.alter_column("lost_sales", "phone", existing_type=sa.String(length=10), nullable=False)
    op.alter_column("complaints", "phone", existing_type=sa.String(length=10), nullable=False)
    op.alter_column("sales_orders", "phone", existing_type=sa.String(length=10), nullable=False)
