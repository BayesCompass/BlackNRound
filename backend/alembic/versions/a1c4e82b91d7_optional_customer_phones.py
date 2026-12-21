"""Allow orders, complaints, lost sales and enquiries to omit a mobile number.

Revision ID: a1c4e82b91d7
Revises: f2b7c91a04d6
Create Date: 2026-12-18

Existing customers may have no mobile. These records must be able to store
that absence. This revision only drops NOT NULL. It does not clear or invent
phone numbers, and it does not import business data.

Downgrade restores NOT NULL only when every stored value is present. A null
mobile or phone is valid under this revision, so restoring NOT NULL in that
case would require deleting the row or inventing a number. Those rows stay,
and the column stays nullable.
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


def _restore_not_null(table: str, column: str) -> None:
    bind = op.get_bind()
    missing = bind.execute(sa.text(f"SELECT count(*) FROM {table} WHERE {column} IS NULL")).scalar()
    if missing:
        return
    op.alter_column(table, column, existing_type=sa.String(length=10), nullable=False)


def downgrade() -> None:
    _restore_not_null("enquiries", "mobile")
    _restore_not_null("lost_sales", "phone")
    _restore_not_null("complaints", "phone")
    _restore_not_null("sales_orders", "phone")
