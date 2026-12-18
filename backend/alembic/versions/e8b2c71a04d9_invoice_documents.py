"""invoice documents, tax snapshots, and product unit

Revision ID: e8b2c71a04d9
Revises: d7a1c4e82b90
Create Date: 2026-12-18 10:40:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e8b2c71a04d9"
down_revision: Union[str, Sequence[str], None] = "d7a1c4e82b90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "invoice_documents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dealer_setup_id", sa.Integer(), sa.ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("original_name", sa.String(length=180), nullable=False),
        sa.Column("content_type", sa.String(length=80), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("storage_name", sa.String(length=80), nullable=False),
        sa.Column("extraction_status", sa.String(length=24), nullable=False, server_default="manual"),
        sa.Column("extraction_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("uploaded_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("purchase_invoice_id", sa.Integer(), sa.ForeignKey("purchase_invoices.id", ondelete="RESTRICT")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.add_column("purchase_invoices", sa.Column("document_id", sa.Integer(), sa.ForeignKey("invoice_documents.id", ondelete="RESTRICT")))
    op.add_column("purchase_invoices", sa.Column("idempotency_key", sa.String(length=80)))
    op.add_column("purchase_invoices", sa.Column("supplier_gstin", sa.String(length=15), nullable=False, server_default=""))
    op.add_column("purchase_invoices", sa.Column("cgst_amount", sa.Numeric(14, 2), nullable=False, server_default="0"))
    op.add_column("purchase_invoices", sa.Column("sgst_amount", sa.Numeric(14, 2), nullable=False, server_default="0"))
    op.add_column("purchase_invoices", sa.Column("igst_amount", sa.Numeric(14, 2), nullable=False, server_default="0"))
    op.create_unique_constraint(
        "uq_purchase_invoices_dealer_idempotency",
        "purchase_invoices",
        ["dealer_setup_id", "idempotency_key"],
    )
    op.add_column("purchase_lines", sa.Column("hsn", sa.String(length=32), nullable=False, server_default=""))
    op.add_column("purchase_lines", sa.Column("cgst_amount", sa.Numeric(14, 2), nullable=False, server_default="0"))
    op.add_column("purchase_lines", sa.Column("sgst_amount", sa.Numeric(14, 2), nullable=False, server_default="0"))
    op.add_column("purchase_lines", sa.Column("igst_amount", sa.Numeric(14, 2), nullable=False, server_default="0"))
    op.add_column("products", sa.Column("unit_of_measure", sa.String(length=12), nullable=False, server_default="NOS"))
    op.add_column("products", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))


def downgrade() -> None:
    op.drop_column("products", "is_active")
    op.drop_column("products", "unit_of_measure")
    op.drop_column("purchase_lines", "igst_amount")
    op.drop_column("purchase_lines", "sgst_amount")
    op.drop_column("purchase_lines", "cgst_amount")
    op.drop_column("purchase_lines", "hsn")
    op.drop_constraint("uq_purchase_invoices_dealer_idempotency", "purchase_invoices", type_="unique")
    op.drop_column("purchase_invoices", "igst_amount")
    op.drop_column("purchase_invoices", "sgst_amount")
    op.drop_column("purchase_invoices", "cgst_amount")
    op.drop_column("purchase_invoices", "supplier_gstin")
    op.drop_column("purchase_invoices", "idempotency_key")
    op.drop_column("purchase_invoices", "document_id")
    op.drop_table("invoice_documents")
