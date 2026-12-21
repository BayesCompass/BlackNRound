"""Import-readiness checks for nullable prices, customer mobiles, and MRP display."""

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.auth.passwords import hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.access import User
from app.models.billing import Customer, Vehicle
from app.models.crm import Enquiry
from app.models.products import Product
from app.models.setup import DealerSetup

_OWNER = "9000000901"
_PASSWORD = "ready-pass-1"


def _clear() -> None:
    db = SessionLocal()
    try:
        db.execute(text("DELETE FROM complaint_events"))
        db.execute(text("DELETE FROM complaints"))
        db.execute(text("DELETE FROM lost_sales"))
        db.execute(text("DELETE FROM enquiry_calls"))
        db.execute(text("DELETE FROM enquiries"))
        db.execute(text("DELETE FROM sales_order_emails"))
        db.execute(text("DELETE FROM sales_order_events"))
        db.execute(text("DELETE FROM sales_order_payments"))
        db.execute(text("DELETE FROM sales_order_lines"))
        db.execute(text("DELETE FROM sales_orders"))
        db.execute(text("DELETE FROM customer_payments"))
        db.execute(text("DELETE FROM sales_bill_services"))
        db.execute(text("DELETE FROM sales_bill_lines"))
        db.execute(text("DELETE FROM sales_bills"))
        db.execute(text("DELETE FROM vehicles"))
        db.execute(text("DELETE FROM customers"))
        db.execute(text("DELETE FROM stock_movements"))
        db.execute(text("DELETE FROM stock_lots"))
        db.execute(text("DELETE FROM purchase_lines"))
        db.execute(text("UPDATE purchase_invoices SET document_id = NULL"))
        db.execute(text("DELETE FROM purchase_invoices"))
        db.execute(text("DELETE FROM suppliers WHERE name = 'Ready Depot'"))
        db.execute(text("DELETE FROM price_version_lines"))
        db.execute(text("DELETE FROM price_versions"))
        db.execute(text("DELETE FROM products"))
        db.commit()
    finally:
        db.close()


def _reset() -> int:
    _clear()
    db = SessionLocal()
    try:
        dealer = db.query(DealerSetup).order_by(DealerSetup.id).first()
        assert dealer is not None
        user = db.query(User).filter(User.mobile == _OWNER).one_or_none()
        if user is None:
            db.add(
                User(
                    dealer_setup_id=dealer.id,
                    name="Ready owner",
                    mobile=_OWNER,
                    role="owner",
                    password_hash=hash_password(_PASSWORD),
                    is_active=True,
                )
            )
        db.commit()
        return dealer.id
    finally:
        db.close()


def _client() -> TestClient:
    client = TestClient(app)
    signed = client.post("/api/v1/auth/login", json={"mobile": _OWNER, "password": _PASSWORD})
    assert signed.status_code == 200, signed.text
    return client


def _product(**overrides: object) -> dict:
    body = {
        "brand_code": "MRF",
        "size": "185/65 R15",
        "pattern": "ZLX",
        "load_index": 88,
        "speed_rating": "H",
        "gst_code": "car",
        "invoice": 5000,
        "rsp": 7000,
        "mrp": 8200,
        "selling": 6500,
    }
    body.update(overrides)
    return body


def _customer(dealer_id: int, **overrides: object) -> int:
    db = SessionLocal()
    try:
        values = {
            "dealer_setup_id": dealer_id,
            "name": "No Mobile Customer",
            "mobile": None,
            "source_customer_id": "SRC-100",
            "segment": "Private",
        }
        values.update(overrides)
        customer = Customer(**values)
        db.add(customer)
        db.flush()
        db.add(
            Vehicle(
                customer_id=customer.id,
                vehicle_no="KL 07 NM 1001",
                reg_key="KL07NM1001",
                model="Swift",
            )
        )
        db.commit()
        return customer.id
    finally:
        db.close()


def teardown_module() -> None:
    _clear()


def test_phone_columns_are_nullable_on_the_test_database() -> None:
    db = SessionLocal()
    try:
        assert db.execute(text("SELECT current_database()")).scalar() == "black_n_round_pytest"
        assert db.execute(text("SELECT version_num FROM alembic_version")).scalar() == "d2f6a81c4e90"
        assert db.execute(
            text(
                "SELECT count(*) FROM information_schema.columns "
                "WHERE table_name = 'complaints' AND column_name IN ('sales_bill_id', 'sales_bill_line_id')"
            )
        ).scalar() == 2
        for table, column in (
            ("sales_orders", "phone"),
            ("complaints", "phone"),
            ("lost_sales", "phone"),
            ("enquiries", "mobile"),
        ):
            nullable = db.execute(
                text(
                    "SELECT is_nullable FROM information_schema.columns "
                    "WHERE table_name = :table AND column_name = :column"
                ),
                {"table": table, "column": column},
            ).scalar()
            assert nullable == "YES"
    finally:
        db.close()


def test_product_csv_import_keeps_every_price_separate() -> None:
    _reset()
    owner = _client()
    csv = (
        "brand_code,size,pattern,load_index,speed_rating,gst_code,sku,basic_dealer_price,rsp,mrp,invoice,selling,hsn,gst_rate,xl\n"
        "MRF,185/65 R15,ZLX,88,H,car,MRF-ZLX-185,4200,7000,8200,5000,6500,40111010,18,yes\n"
    )
    imported = owner.post("/api/v1/products/import", files={"file": ("products.csv", csv, "text/csv")})
    assert imported.status_code == 200, imported.text
    row = next(item for item in imported.json()["products"] if item["sku"] == "MRF-ZLX-185")
    assert row["basic_dealer_price"] == 4200
    assert row["rsp"] == 7000
    assert row["mrp"] == 8200
    assert row["invoice"] == 5000
    assert row["selling"] == 6500
    assert row["hsn"] == "40111010"
    assert row["extra_load"] is True
    owner.close()


def test_product_csv_import_leaves_a_missing_invoice_blank() -> None:
    _reset()
    owner = _client()
    csv = (
        "brand_code,size,pattern,load_index,speed_rating,gst_code,sku,rsp,mrp,invoice,selling\n"
        "MRF,185/65 R15,ZLX,88,H,car,MRF-NO-INV,7000,8200,,6500\n"
    )
    preview = owner.post("/api/v1/products/import/preview", files={"file": ("products.csv", csv, "text/csv")})
    assert preview.status_code == 200, preview.text
    assert preview.json()["errors"] == []
    assert len(preview.json()["ready"]) == 1
    imported = owner.post("/api/v1/products/import", files={"file": ("products.csv", csv, "text/csv")})
    assert imported.status_code == 200, imported.text
    row = next(item for item in imported.json()["products"] if item["pattern"] == "ZLX")
    assert row.get("invoice") is None
    assert row["rsp"] == 7000
    assert row["selling"] == 6500
    db = SessionLocal()
    try:
        product = db.query(Product).filter(Product.sku == "MRF-NO-INV").one()
        assert product.invoice_price is None
        assert float(product.rsp_price) == 7000
        assert float(product.selling_price) == 6500
    finally:
        db.close()
    owner.close()


def test_product_csv_import_does_not_copy_rsp_or_mrp_into_selling() -> None:
    _reset()
    owner = _client()
    csv = (
        "brand_code,size,pattern,load_index,speed_rating,gst_code,sku,rsp,mrp,invoice,selling\n"
        "MRF,185/65 R15,ZLX,88,H,car,MRF-NO-SELL,7000,8200,5000,\n"
    )
    imported = owner.post("/api/v1/products/import", files={"file": ("products.csv", csv, "text/csv")})
    assert imported.status_code == 200, imported.text
    row = next(item for item in imported.json()["products"] if item["pattern"] == "ZLX")
    assert row.get("selling") is None
    assert row["rsp"] == 7000
    assert row["mrp"] == 8200
    db = SessionLocal()
    try:
        product = db.query(Product).filter(Product.sku == "MRF-NO-SELL").one()
        assert product.selling_price is None
        assert float(product.rsp_price) == 7000
        assert float(product.mrp) == 8200
    finally:
        db.close()
    owner.close()


def test_product_csv_import_rejects_a_duplicate_sku() -> None:
    _reset()
    owner = _client()
    csv = (
        "brand_code,size,pattern,load_index,speed_rating,gst_code,sku,invoice,rsp,selling\n"
        "MRF,185/65 R15,ZLX,88,H,car,DUP-SKU,5000,7000,6500\n"
        "MRF,195/65 R15,ZVTS,91,V,car,DUP-SKU,5600,7600,7100\n"
    )
    preview = owner.post("/api/v1/products/import/preview", files={"file": ("products.csv", csv, "text/csv")})
    assert preview.status_code == 200, preview.text
    assert preview.json()["errors"]
    assert any("SKU" in row["error"] for row in preview.json()["errors"])
    blocked = owner.post("/api/v1/products/import", files={"file": ("products.csv", csv, "text/csv")})
    assert blocked.status_code == 422
    db = SessionLocal()
    try:
        assert db.query(Product).count() == 0
    finally:
        db.close()
    owner.close()


def test_product_csv_import_updates_an_existing_product_without_changing_its_id() -> None:
    _reset()
    owner = _client()
    created = owner.post("/api/v1/products", json=_product(sku="MRF-KEEP-ID", selling=None, invoice=None))
    assert created.status_code == 201, created.text
    product_id = created.json()["products"][0]["id"]
    csv = (
        "brand_code,size,pattern,load_index,speed_rating,gst_code,sku,invoice,rsp,mrp,selling\n"
        "MRF,185/65 R15,ZLX,88,H,car,MRF-KEEP-ID,5100,7100,8300,6600\n"
    )
    preview = owner.post("/api/v1/products/import/preview", files={"file": ("products.csv", csv, "text/csv")})
    assert preview.status_code == 200, preview.text
    assert preview.json()["errors"] == []
    imported = owner.post("/api/v1/products/import", files={"file": ("products.csv", csv, "text/csv")})
    assert imported.status_code == 200, imported.text
    rows = [item for item in imported.json()["products"] if item["pattern"] == "ZLX"]
    assert len(rows) == 1
    assert rows[0]["id"] == product_id
    assert rows[0]["selling"] == 6600
    owner.close()


def test_null_mobile_customer_order_complaint_and_lost_sale() -> None:
    dealer_id = _reset()
    owner = _client()
    created = owner.post("/api/v1/products", json=_product())
    assert created.status_code == 201, created.text
    product_id = created.json()["products"][0]["id"]
    customer_id = _customer(dealer_id)
    found = owner.get("/api/v1/orders/customers", params={"q": "SRC-100"})
    assert found.status_code == 200, found.text
    assert found.json()["items"][0]["id"] == customer_id
    assert found.json()["items"][0]["mobile"] is None
    by_vehicle = owner.get("/api/v1/complaints/customers", params={"q": "KL 07 NM 1001"})
    assert by_vehicle.status_code == 200, by_vehicle.text
    assert by_vehicle.json()["items"][0]["id"] == customer_id

    order = owner.post(
        "/api/v1/orders/sales",
        json={
            "idempotency_key": "null-mobile-order",
            "customer_id": customer_id,
            "customer_name": "No Mobile Customer",
            "phone": "",
            "lines": [{"product_id": product_id, "quantity": 1, "unit_price": 6500}],
        },
    )
    assert order.status_code == 201, order.text
    assert order.json()["order"]["phone"] in (None, "")
    db = SessionLocal()
    try:
        saved = db.execute(text("SELECT phone, customer_id FROM sales_orders")).one()
        assert saved.phone is None
        assert saved.customer_id == customer_id
        customer = db.get(Customer, customer_id)
        assert customer is not None
        assert customer.mobile is None
    finally:
        db.close()

    supplier = owner.post(
        "/api/v1/suppliers",
        json={"name": "Ready Depot", "gstin": "32ABCDE1234F1Z5", "credit_days": 30, "brands": ["MRF"]},
    )
    assert supplier.status_code == 201, supplier.text
    shop = next(row["id"] for row in owner.get("/api/v1/locations").json()["items"] if row["code"] == "SHOP")
    stocked = owner.post(
        "/api/v1/inward/invoices",
        json={
            "supplier_id": supplier.json()["id"],
            "invoice_number": "READY-NULL-MOBILE",
            "invoice_date": "2026-12-01",
            "paid_now": False,
            "lines": [
                {
                    "product_id": product_id,
                    "description": "MRF",
                    "quantity": 1,
                    "rate": 5000,
                    "trade_percent": 0,
                    "dot": "",
                    "location_id": shop,
                }
            ],
        },
    )
    assert stocked.status_code == 201, stocked.text
    bill = owner.post(
        "/api/v1/billing/bills",
        json={
            "idempotency_key": "null-mobile-bill",
            "customer_id": customer_id,
            "name": "No Mobile Customer",
            "phone": "",
            "segment": "Private",
            "vehicle_no": "KL 07 NM 1001",
            "payment_mode": "Cash",
            "paid_amount": 7670,
            "lines": [{"product_id": product_id, "quantity": 1, "price": 6500}],
            "services": [],
        },
    )
    assert bill.status_code == 201, bill.text
    assert bill.json()["phone"] in (None, "")
    db = SessionLocal()
    try:
        from app.models.billing import SalesBillLine

        line_id = db.query(SalesBillLine.id).filter(SalesBillLine.bill_id == bill.json()["id"]).one()[0]
    finally:
        db.close()
    missing_purchase = owner.post(
        "/api/v1/complaints",
        json={
            "customer_id": customer_id,
            "brand_code": "MRF",
            "size": "185/65 R15",
            "reason": "Noise",
        },
    )
    assert missing_purchase.status_code == 422, missing_purchase.text
    complaint = owner.post(
        "/api/v1/complaints",
        json={
            "customer_id": customer_id,
            "sales_bill_id": bill.json()["id"],
            "sales_bill_line_id": line_id,
            "reason": "Noise",
        },
    )
    assert complaint.status_code == 201, complaint.text
    item = complaint.json()["items"][0]
    assert item["customer"] == "No Mobile Customer"
    assert item["phone"] in (None, "")
    assert item["vehicle"] == "KL 07 NM 1001"

    lost = owner.post(
        "/api/v1/billing/lost-sales",
        json={
            "customer_id": customer_id,
            "name": "No Mobile Customer",
            "size": "185/65 R15",
            "quantity": 2,
            "reason": "Just enquiring",
            "vehicle_no": "KL 07 NM 1001",
        },
    )
    assert lost.status_code == 201, lost.text
    enquiry = owner.get("/api/v1/enquiries", params={"called": "all", "source": "walk_in_no_purchase"})
    assert enquiry.status_code == 200, enquiry.text
    row = next(item for item in enquiry.json()["items"] if item["customer_name"] == "No Mobile Customer")
    assert row["mobile"] is None
    db = SessionLocal()
    try:
        stored = db.query(Enquiry).filter(Enquiry.id == lost.json()["enquiry_id"]).one()
        assert stored.mobile is None
        customer = db.get(Customer, customer_id)
        assert customer is not None and customer.mobile is None
    finally:
        db.close()
    owner.close()


def test_billing_rejects_a_missing_selling_price_and_mrp_stays_separate() -> None:
    _reset()
    owner = _client()
    missing = owner.post(
        "/api/v1/products",
        json=_product(sku="MRP-MISSING", mrp=None, selling=None, rsp=7000),
    )
    assert missing.status_code == 201, missing.text
    absent = missing.json()["products"][0]
    assert absent.get("mrp") is None
    assert absent.get("mrp_incl") is None
    assert absent["rsp"] == 7000
    assert absent["rsp_incl"] == round(7000 * 1.18)
    assert absent.get("selling") is None

    present = owner.post(
        "/api/v1/products",
        json=_product(pattern="ZVTS", size="195/65 R15", sku="MRP-PRESENT", mrp=9100, selling=None, rsp=7600),
    )
    assert present.status_code == 201, present.text
    stored = next(item for item in present.json()["products"] if item["sku"] == "MRP-PRESENT")
    assert stored["mrp"] == 9100
    assert stored["mrp_incl"] == 9100
    assert stored["rsp_incl"] == round(7600 * 1.18)
    assert stored.get("selling") is None

    refused = owner.post(
        "/api/v1/billing/bills",
        json={
            "idempotency_key": "missing-selling",
            "phone": "9876500901",
            "name": "Price check",
            "payment_mode": "Cash",
            "paid_amount": 7000,
            "lines": [{"product_id": absent["id"], "quantity": 1, "price": 7000}],
        },
    )
    assert refused.status_code == 422, refused.text
    assert "selling price" in refused.json()["detail"].lower()
    db = SessionLocal()
    try:
        product = db.get(Product, absent["id"])
        assert product is not None
        assert product.selling_price is None
        assert float(product.rsp_price) == 7000
    finally:
        db.close()
    owner.close()
