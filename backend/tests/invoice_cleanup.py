"""Drop uploaded invoice files before purchase invoices, because the two rows reference each other."""

from sqlalchemy import text
from sqlalchemy.orm import Session


def drop_invoice_documents(db: Session, present: set[str]) -> None:
    if "invoice_documents" not in present:
        return
    if "purchase_invoices" in present:
        db.execute(text("UPDATE purchase_invoices SET document_id = NULL"))
    db.execute(text("UPDATE invoice_documents SET purchase_invoice_id = NULL"))
    db.execute(text("DELETE FROM invoice_documents"))
