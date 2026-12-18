"""Invoice upload, extraction fallback, GST snapshots, and product import."""

from datetime import date
from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy import func, select, text

from app.db.session import SessionLocal
from app.main import app
from app.models.inventory import InvoiceDocument, PurchaseInvoice, PurchaseLine, StockLot
from app.models.products import GstCategory, GstRateHistory, Product
from app.core.config import settings
from app.services import inward_admin
from app.utils.dates import workshop_today
from tests.test_inward import _client, _invoice, _product, _reset, _shop, _supplier

_OWNER = "9000000601"
_COUNTER = "9000000603"


def _pdf(text_body: str) -> bytes:
    stream = f"BT /F1 12 Tf 40 750 Td ({text_body}) Tj ET".encode()
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        b"4 0 obj << /Length " + str(len(stream)).encode() + b" >> stream\n" + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n".encode())
    out.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        out.extend(f"{offset:010d} 00000 n \n".encode())
    out.extend(f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return bytes(out)


def _png(text_body: str) -> bytes:
    image = Image.new("RGB", (900, 200), "white")
    draw = ImageDraw.Draw(image)
    draw.text((20, 80), text_body, fill="black")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def test_upload_extracts_pdf_and_does_not_post_stock() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    counter = _client("counter", _COUNTER)
    try:
        product_id = _product(owner)
        _supplier(owner, "Inward Depot", "32ABCDE1234F1Z5", ["MRF"])
        pdf = _pdf("Supplier GSTIN 32ABCDE1234F1Z5 Invoice No INV-77 Invoice Date 01/12/2026 MRF ZLX 185/65 R15 Qty 2 Rate 5000 HSN 401110")
        uploaded = owner.post("/api/v1/inward/documents", files={"file": ("bill.pdf", pdf, "application/pdf")})
        assert uploaded.status_code == 201, uploaded.text
        body = uploaded.json()
        assert body["supplier_gstin"] == "32ABCDE1234F1Z5"
        assert body["supplier_matched"] is True
        assert body["invoice_number"] == "INV-77"
        assert body["status"] in {"extracted", "low"}
        assert body["lines"]
        assert body["lines"][0]["product_id"] == product_id
        db = SessionLocal()
        try:
            assert db.scalar(select(func.count()).select_from(StockLot)) == 0
            assert db.scalar(select(func.count()).select_from(PurchaseInvoice)) == 0
            assert db.scalar(text("SELECT current_database()")) == "black_n_round_pytest"
        finally:
            db.close()
        denied = counter.post("/api/v1/inward/documents", files={"file": ("bill.pdf", pdf, "application/pdf")})
        assert denied.status_code == 403
        bad = owner.post("/api/v1/inward/documents", files={"file": ("bill.txt", b"hello", "text/plain")})
        assert bad.status_code == 422
        photo = owner.post("/api/v1/inward/documents", files={"file": ("bill.png", _png("32ABCDE1234F1Z5"), "image/png")})
        assert photo.status_code == 201, photo.text
        assert photo.json()["status"] in {"extracted", "low", "failed", "unavailable"}
        missing = owner.get("/api/v1/inward/documents/999999/file")
        assert missing.status_code == 404
        stored = owner.get(f"/api/v1/inward/documents/{body['document_id']}/file")
        assert stored.status_code == 200
        assert stored.content.startswith(b"%PDF")
    finally:
        owner.close()
        counter.close()
        _reset()


def test_posting_snapshots_tax_and_replays_the_same_key() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        product_id = _product(owner)
        supplier_id = _supplier(owner, "Inward Depot", "32ABCDE1234F1Z5", ["MRF"])
        shop_id = _shop(owner)
        pdf = _pdf("Invoice No INV-88")
        document_id = owner.post("/api/v1/inward/documents", files={"file": ("bill.pdf", pdf, "application/pdf")}).json()["document_id"]
        payload = _invoice(supplier_id, product_id, shop_id, invoice_number="INV-88")
        payload["document_id"] = document_id
        payload["idempotency_key"] = "inward-88"
        payload["due_date"] = "2026-12-31"
        posted = owner.post("/api/v1/inward/invoices", json=payload)
        assert posted.status_code == 201, posted.text
        again = owner.post("/api/v1/inward/invoices", json=payload)
        assert again.status_code == 201, again.text
        assert again.json()["message"] == "That invoice was already posted."
        db = SessionLocal()
        try:
            assert db.scalar(select(func.count()).select_from(StockLot)) == 1
            invoice = db.query(PurchaseInvoice).one()
            line = db.query(PurchaseLine).one()
            assert invoice.document_id == document_id
            assert invoice.due_date == date(2026, 12, 31)
            assert float(line.rate) == 5000
            assert line.hsn
            assert float(line.cgst_amount) + float(line.sgst_amount) + float(line.igst_amount) == float(invoice.gst_amount)
            if invoice.interstate:
                assert float(invoice.igst_amount) == float(invoice.gst_amount)
                assert float(invoice.cgst_amount) == 0
            else:
                assert float(invoice.igst_amount) == 0
                assert float(invoice.cgst_amount) + float(invoice.sgst_amount) == float(invoice.gst_amount)
            document = db.get(InvoiceDocument, document_id)
            assert document is not None and document.purchase_invoice_id == invoice.id
        finally:
            db.close()
        price = owner.patch(f"/api/v1/products/{product_id}/prices", json={"invoice": 6100, "rsp": 7000, "selling": 6500})
        assert price.status_code == 200, price.text
        db = SessionLocal()
        try:
            assert float(db.query(PurchaseLine).one().rate) == 5000
            assert float(db.query(PurchaseLine).one().gst_rate) == 18
        finally:
            db.close()
        changed = owner.patch("/api/v1/products/gst/car", json={"rate": 28, "hsn": "401110", "effective_from": "18 Dec 2026"})
        assert changed.status_code == 200, changed.text
        db = SessionLocal()
        try:
            assert float(db.query(PurchaseLine).one().gst_rate) == 18
        finally:
            db.close()
        later = owner.post(
            "/api/v1/inward/invoices",
            json=_invoice(supplier_id, product_id, shop_id, invoice_number="INV-OLD", invoice_date="2026-12-01"),
        )
        assert later.status_code == 201, later.text
        current = owner.post(
            "/api/v1/inward/invoices",
            json=_invoice(
                supplier_id,
                product_id,
                shop_id,
                invoice_number="INV-NEW",
                invoice_date=workshop_today().isoformat(),
            ),
        )
        assert current.status_code == 201, current.text
        db = SessionLocal()
        try:
            old = db.query(PurchaseLine).join(PurchaseInvoice).filter(PurchaseInvoice.invoice_number == "INV-OLD").one()
            fresh = db.query(PurchaseLine).join(PurchaseInvoice).filter(PurchaseInvoice.invoice_number == "INV-NEW").one()
            assert float(old.gst_rate) == 18
            assert float(fresh.gst_rate) == 28
            category = db.query(GstCategory).filter(GstCategory.code == "car").one()
            category.rate = 18
            category.hsn = "4011 10"
            db.query(Product).filter(Product.id == product_id).update({Product.invoice_price: 5000})
            db.commit()
        finally:
            db.close()
        _restore_car_gst()
        failed = owner.post(
            "/api/v1/inward/invoices",
            json=_invoice(
                supplier_id,
                product_id,
                shop_id,
                invoice_number="INV-BAD",
                lines=[
                    {"product_id": product_id, "quantity": 1, "rate": 5000, "trade_percent": 0, "dot": "", "location_id": shop_id},
                    {"product_id": 999999, "quantity": 1, "rate": 5000, "trade_percent": 0, "dot": "", "location_id": shop_id},
                ],
            ),
        )
        assert failed.status_code == 404
        db = SessionLocal()
        try:
            assert db.query(PurchaseInvoice).filter(PurchaseInvoice.invoice_number == "INV-BAD").count() == 0
        finally:
            db.close()
    finally:
        _restore_car_gst()
        owner.close()
        _reset()


def _restore_car_gst() -> None:
    db = SessionLocal()
    try:
        assert db.scalar(text("SELECT current_database()")) == "black_n_round_pytest"
        category = db.query(GstCategory).filter(GstCategory.code == "car").one_or_none()
        if category is None:
            return
        db.query(GstRateHistory).filter(GstRateHistory.category_id == category.id).delete()
        category.rate = 18
        category.hsn = "4011 10"
        category.effective_from = "22 Sep 2025"
        db.commit()
    finally:
        db.close()


def test_product_import_previews_duplicates_and_waits_for_confirmation() -> None:
    _reset()
    owner = _client("owner", "9000000601")
    try:
        _product(owner)
        csv = (
            "brand_code,size,pattern,load_index,speed_rating,gst_code,invoice,rsp,selling\n"
            "MRF,185/65 R15,ZLX,88,H,car,5000,7000,6500\n"
            "MRF,195/65 R15,ZVTS,91,V,car,5600,7600,7100\n"
            "NOPE,195/65 R15,Bad,91,V,car,5600,7600,7100\n"
        )
        preview = owner.post("/api/v1/products/import/preview", files={"file": ("products.csv", csv, "text/csv")})
        assert preview.status_code == 200, preview.text
        body = preview.json()
        assert len(body["ready"]) == 1
        assert len(body["duplicates"]) == 1
        assert len(body["errors"]) == 1
        blocked = owner.post("/api/v1/products/import", files={"file": ("products.csv", csv, "text/csv")})
        assert blocked.status_code == 422
        good = (
            "brand_code,size,pattern,load_index,speed_rating,gst_code,invoice,rsp,selling\n"
            "MRF,195/65 R15,ZVTS,91,V,car,5600,7600,7100\n"
        )
        imported = owner.post("/api/v1/products/import", files={"file": ("products.csv", good, "text/csv")})
        assert imported.status_code == 200, imported.text
        row = next(item for item in imported.json()["products"] if item["pattern"] == "ZVTS")
        assert row["hsn"]
        assert row["unit_of_measure"] == "NOS"
        assert row["is_active"] is True
        db = SessionLocal()
        try:
            assert db.query(Product).filter(Product.pattern == "ZVTS").count() == 1
        finally:
            db.close()
    finally:
        owner.close()
        _reset()


def test_extractor_none_keeps_manual_entry(monkeypatch) -> None:
    _reset()
    owner = _client("owner", _OWNER)
    monkeypatch.setattr(settings, "invoice_extractor", "none")
    try:
        pdf = _pdf("Invoice No INV-NONE 32ABCDE1234F1Z5")
        uploaded = owner.post("/api/v1/inward/documents", files={"file": ("bill.pdf", pdf, "application/pdf")})
        assert uploaded.status_code == 201, uploaded.text
        body = uploaded.json()
        assert body["status"] == "unavailable"
        assert body["invoice_number"] == ""
        assert body["lines"] == []
        db = SessionLocal()
        try:
            assert db.scalar(select(func.count()).select_from(StockLot)) == 0
        finally:
            db.close()
    finally:
        owner.close()
        _reset()


def test_interstate_invoice_stores_igst_only() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        product_id = _product(owner)
        business = owner.get("/api/v1/settings/business")
        assert business.status_code == 200, business.text
        previous = business.json()
        saved = owner.put(
            "/api/v1/settings/business",
            json={
                "trade_name": previous["trade_name"] or "Test workshop",
                "legal_name": previous["legal_name"],
                "gstin": "32AAAAA0000A1Z5",
                "phone": previous["phone"],
                "email": previous["email"],
                "address": previous["address"],
            },
        )
        assert saved.status_code == 200, saved.text
        supplier_id = _supplier(owner, "Inward Other", "27ABCDE1234F1Z5", ["MRF"])
        shop_id = _shop(owner)
        posted = owner.post("/api/v1/inward/invoices", json=_invoice(supplier_id, product_id, shop_id, invoice_number="IGST-1"))
        assert posted.status_code == 201, posted.text
        local_supplier = _supplier(owner, "Inward Local", "32ABCDE1234F1Z5", ["MRF"])
        local = owner.post("/api/v1/inward/invoices", json=_invoice(local_supplier, product_id, shop_id, invoice_number="CGST-1"))
        assert local.status_code == 201, local.text
        db = SessionLocal()
        try:
            interstate = db.query(PurchaseInvoice).filter(PurchaseInvoice.invoice_number == "IGST-1").one()
            assert interstate.interstate is True
            assert float(interstate.igst_amount) == float(interstate.gst_amount)
            assert float(interstate.cgst_amount) == 0
            assert float(interstate.sgst_amount) == 0
            same = db.query(PurchaseInvoice).filter(PurchaseInvoice.invoice_number == "CGST-1").one()
            assert same.interstate is False
            assert float(same.igst_amount) == 0
            assert float(same.cgst_amount) + float(same.sgst_amount) == float(same.gst_amount)
        finally:
            db.close()
        if previous["gstin"]:
            owner.put(
                "/api/v1/settings/business",
                json={
                    "trade_name": previous["trade_name"] or "Test workshop",
                    "legal_name": previous["legal_name"],
                    "gstin": previous["gstin"],
                    "phone": previous["phone"],
                    "email": previous["email"],
                    "address": previous["address"],
                },
            )
        else:
            db = SessionLocal()
            try:
                db.execute(text("DELETE FROM business_profiles"))
                db.commit()
            finally:
                db.close()
    finally:
        owner.close()
        _reset()



def test_posting_rolls_back_when_the_second_lot_fails(monkeypatch) -> None:
    _reset()
    owner = _client("owner", _OWNER)
    calls = {"count": 0}
    real = inward_admin.receive_lot

    def fail_second(*args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 2:
            raise RuntimeError("stock write failed")
        return real(*args, **kwargs)

    monkeypatch.setattr(inward_admin, "receive_lot", fail_second)
    try:
        product_id = _product(owner)
        supplier_id = _supplier(owner, "Inward Depot", "32ABCDE1234F1Z5", ["MRF"])
        shop_id = _shop(owner)
        payload = _invoice(
            supplier_id,
            product_id,
            shop_id,
            invoice_number="ROLL-1",
            lines=[
                {"product_id": product_id, "quantity": 1, "rate": 5000, "trade_percent": 0, "dot": "38/26", "location_id": shop_id},
                {"product_id": product_id, "quantity": 1, "rate": 5000, "trade_percent": 0, "dot": "39/26", "location_id": shop_id},
            ],
        )
        try:
            failed = owner.post("/api/v1/inward/invoices", json=payload)
            assert failed.status_code >= 500
        except RuntimeError:
            pass
        db = SessionLocal()
        try:
            assert db.query(PurchaseInvoice).filter(PurchaseInvoice.invoice_number == "ROLL-1").count() == 0
            assert db.scalar(select(func.count()).select_from(StockLot)) == 0
        finally:
            db.close()
    finally:
        owner.close()
        _reset()


def test_matched_purchase_order_is_received_once() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        product_id = _product(owner)
        supplier_id = _supplier(owner, "Inward Depot", "32ABCDE1234F1Z5", ["MRF"])
        shop_id = _shop(owner)
        created = owner.post(
            "/api/v1/orders/purchase",
            json={
                "idempotency_key": "po-upload-1",
                "supplier_id": supplier_id,
                "status": "Placed",
                "lines": [{"product_id": product_id, "quantity": 2, "unit_cost": 4500}],
            },
        )
        assert created.status_code == 201, created.text
        order = created.json()["order"]
        pdf = _pdf(f"Purchase order {order['number']} Invoice No INV-PO")
        uploaded = owner.post("/api/v1/inward/documents", files={"file": ("bill.pdf", pdf, "application/pdf")})
        assert uploaded.status_code == 201, uploaded.text
        assert uploaded.json()["purchase_order_id"] == order["id"]
        line_id = uploaded.json()["purchase_order_lines"][0]["id"]
        payload = _invoice(supplier_id, product_id, shop_id, invoice_number="INV-PO", purchase_order_id=order["id"])
        payload["lines"][0]["purchase_order_line_id"] = line_id
        payload["lines"][0]["quantity"] = 2
        payload["document_id"] = uploaded.json()["document_id"]
        payload["idempotency_key"] = "po-receive-1"
        posted = owner.post("/api/v1/inward/invoices", json=payload)
        assert posted.status_code == 201, posted.text
        again = owner.post("/api/v1/inward/invoices", json=payload)
        assert again.json()["message"] == "That invoice was already posted."
        listed = owner.get("/api/v1/orders").json()["purchase_orders"][0]
        assert listed["lines"][0]["received"] == 2
        db = SessionLocal()
        try:
            assert db.scalar(select(func.count()).select_from(StockLot)) == 1
        finally:
            db.close()
    finally:
        owner.close()
        _reset()

