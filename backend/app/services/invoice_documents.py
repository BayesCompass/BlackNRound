"""Store uploaded invoices and return a review draft. Upload does not post stock."""

from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth.errors import AuthFailure
from app.core.config import REPO_ROOT, settings
from app.models.access import User
from app.models.inventory import InvoiceDocument
from app.models.products import CatalogueBrand, Product, TyreSize
from app.models.orders import PurchaseOrder, PurchaseOrderLine
from app.models.settings import Supplier
from app.services.invoice_extract import extract_invoice
from app.services.products_admin import ensure_catalogue

_TYPES = {
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/png": ".png",
}


def max_bytes() -> int:
    return settings.invoice_max_bytes


def store_root() -> Path:
    configured = settings.invoice_store_dir.strip()
    root = Path(configured) if configured else REPO_ROOT / "var" / "invoice-documents"
    root.mkdir(parents=True, exist_ok=True)
    return root.resolve()


def upload_invoice(db: Session, actor: User, filename: str, content: bytes) -> dict:
    workshop_id = actor.dealer_setup_id
    ensure_catalogue(db, workshop_id)
    if not content:
        raise AuthFailure(422, "Choose a PDF or photo of the invoice.")
    if len(content) > settings.invoice_max_bytes:
        raise AuthFailure(422, "The invoice file is larger than 8 MB.")
    content_type = _sniff(content)
    if content_type is None:
        raise AuthFailure(422, "Upload a PDF, JPG, or PNG invoice.")
    digest = hashlib.sha256(content).hexdigest()
    storage_name = f"{uuid.uuid4().hex}{_TYPES[content_type]}"
    folder = store_root() / str(workshop_id)
    folder.mkdir(parents=True, exist_ok=True)
    path = (folder / storage_name).resolve()
    if store_root() not in path.parents:
        raise AuthFailure(422, "The invoice could not be stored.")
    path.write_bytes(content)
    path.chmod(0o600)
    extracted = extract_invoice(content, content_type)
    matched = _match(db, workshop_id, extracted)
    document = InvoiceDocument(
        dealer_setup_id=workshop_id,
        original_name=_safe_name(filename),
        content_type=content_type,
        byte_size=len(content),
        sha256=digest,
        storage_name=storage_name,
        extraction_status=extracted["status"],
        extraction_json=json.dumps(matched),
        uploaded_by=actor.id,
    )
    db.add(document)
    db.flush()
    matched["document_id"] = document.id
    matched["file_name"] = document.original_name
    return matched


def read_document(db: Session, actor: User, document_id: int) -> tuple[InvoiceDocument, Path]:
    document = db.get(InvoiceDocument, document_id)
    if document is None or document.dealer_setup_id != actor.dealer_setup_id:
        raise AuthFailure(404, "That invoice file was not found.")
    path = (store_root() / str(document.dealer_setup_id) / document.storage_name).resolve()
    if store_root() not in path.parents or not path.is_file():
        raise AuthFailure(404, "That invoice file was not found.")
    return document, path


def _safe_name(filename: str) -> str:
    name = Path(filename or "invoice").name.replace('"', "").replace("\r", "").replace("\n", "").strip()
    return (name or "invoice")[:180]


def _sniff(content: bytes) -> str | None:
    if content.startswith(b"%PDF"):
        return "application/pdf"
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    return None


def _match(db: Session, workshop_id: int, extracted: dict) -> dict:
    suppliers = db.query(Supplier).filter(Supplier.dealer_setup_id == workshop_id).all()
    gstin = (extracted.get("supplier_gstin") or "").upper()
    supplier = next((row for row in suppliers if row.gstin and row.gstin.upper() == gstin), None)
    brands = {row.id: row for row in db.query(CatalogueBrand).filter(CatalogueBrand.dealer_setup_id == workshop_id)}
    sizes = {row.id: row for row in db.query(TyreSize).filter(TyreSize.dealer_setup_id == workshop_id)}
    products = (
        db.query(Product)
        .filter(Product.dealer_setup_id == workshop_id, Product.is_active.is_(True))
        .all()
    )
    lines = []
    for line in extracted.get("lines") or []:
        size = (line.get("size") or "").replace(" ", "").upper()
        brand_name = (line.get("brand") or "").casefold()
        description = (line.get("description") or "").casefold()
        if not brand_name:
            named = [
                brand
                for brand in brands.values()
                if brand.name.casefold() in description or brand.code.casefold() in description
            ]
            if len(named) == 1:
                brand_name = named[0].name.casefold()
        matches = []
        for product in products:
            label = sizes.get(product.size_id)
            brand = brands.get(product.brand_id)
            if label is None or brand is None:
                continue
            if label.label.replace(" ", "").upper() != size:
                continue
            if brand_name and brand.name.casefold() != brand_name and brand.code.casefold() != brand_name:
                continue
            matches.append(product)
        patterned = [product for product in matches if product.pattern and product.pattern.casefold() in description]
        if len(patterned) == 1:
            matches = patterned
        product_id = matches[0].id if len(matches) == 1 else None
        match = "matched" if product_id else ("ambiguous" if len(matches) > 1 else "unmatched")
        if match != "matched":
            extracted.setdefault("low_confidence", [])
            if "unmatched product" not in extracted["low_confidence"]:
                extracted["low_confidence"].append("unmatched product")
        lines.append({**line, "product_id": product_id, "match": match})
    order = None
    reference = (extracted.get("purchase_order") or "").strip()
    if reference:
        order = (
            db.query(PurchaseOrder)
            .filter(
                PurchaseOrder.dealer_setup_id == workshop_id,
                func.lower(PurchaseOrder.number) == reference.casefold(),
            )
            .one_or_none()
        )
    order_lines = []
    if order is not None:
        order_lines = [
            {
                "id": row.id,
                "product_id": row.product_id,
                "outstanding": row.quantity - row.received_quantity,
            }
            for row in db.query(PurchaseOrderLine).filter(PurchaseOrderLine.order_id == order.id)
        ]
    status = extracted.get("status")
    if extracted.get("low_confidence") and status == "extracted":
        status = "low"
    return {
        **extracted,
        "status": status,
        "supplier_id": supplier.id if supplier is not None else None,
        "supplier_matched": supplier is not None,
        "purchase_order_id": order.id if order is not None else None,
        "purchase_order_lines": order_lines,
        "lines": lines,
    }

