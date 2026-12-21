"""Approved source SKU, separate reference prices, and customer schema rules."""

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.auth.passwords import hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.access import User
from app.models.billing import Customer, Vehicle
from app.models.products import Product
from app.models.setup import DealerSetup

_OWNER = "9000000801"
_PASSWORD = "schema-pass-1"


def _clear() -> None:
    db = SessionLocal()
    try:
        db.execute(text("DELETE FROM customer_payments"))
        db.execute(text("DELETE FROM sales_bill_services"))
        db.execute(text("DELETE FROM sales_bill_lines"))
        db.execute(text("DELETE FROM sales_bills"))
        db.execute(text("DELETE FROM vehicles"))
        db.execute(text("DELETE FROM customers"))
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
                    name="Schema owner",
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
        "brand_code": "MIC",
        "size": "185/65 R15",
        "pattern": "Primacy",
        "load_index": 88,
        "speed_rating": "H",
        "gst_code": "car",
        "sku": "MIC-PRI-1856515",
        "hsn": "40111010",
        "extra_load": True,
        "basic_dealer_price": 4200,
        "rsp": 6100,
        "mrp": 7200,
    }
    body.update(overrides)
    return body


def teardown_module() -> None:
    _clear()


def test_migration_targets_the_test_database() -> None:
    db = SessionLocal()
    try:
        name = db.execute(text("SELECT current_database()")).scalar()
        revision = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
        assert name == "black_n_round_pytest"
        assert revision == "d2f6a81c4e90"
        purchase_columns = db.execute(
            text(
                "SELECT count(*) FROM information_schema.columns "
                "WHERE table_name = 'complaints' AND column_name IN ('sales_bill_id', 'sales_bill_line_id')"
            )
        ).scalar()
        assert purchase_columns == 2
        mobile_null = db.execute(
            text(
                "SELECT is_nullable FROM information_schema.columns "
                "WHERE table_name = 'customers' AND column_name = 'mobile'"
            )
        ).scalar()
        assert mobile_null == "YES"
    finally:
        db.close()


def test_product_can_exist_without_invoice_or_selling_price() -> None:
    _reset()
    owner = _client()
    created = owner.post("/api/v1/products", json=_product())
    assert created.status_code == 201, created.text
    product = created.json()["products"][0]
    assert product["id"] > 0
    assert product["sku"] == "MIC-PRI-1856515"
    assert product["hsn"] == "40111010"
    assert product["extra_load"] is True
    assert product["basic_dealer_price"] == 4200
    assert product["rsp"] == 6100
    assert product["mrp"] == 7200
    assert "selling" not in product or product["selling"] is None
    assert "invoice" not in product or product["invoice"] is None
    duplicate = owner.post("/api/v1/products", json=_product(pattern="Other", size="195/65 R15"))
    assert duplicate.status_code == 409
    assert "SKU" in duplicate.json()["detail"]
    hankook = owner.post(
        "/api/v1/products",
        json=_product(brand_code="HK", pattern="Kinergy", sku="HK-KIN-1856515", extra_load=False),
    )
    assert hankook.status_code == 201, hankook.text


def test_price_list_keeps_selling_price_separate_from_rsp_and_mrp() -> None:
    _reset()
    owner = _client()
    created = owner.post("/api/v1/products", json=_product(sku="MIC-PRICE-1"))
    product_id = created.json()["products"][0]["id"]
    saved = owner.post(
        "/api/v1/products/brands/MIC/price-lists",
        json={
            "effective_on": "2026-12-18",
            "file_name": "Entered in the shop",
            "rows": [
                {
                    "product_id": product_id,
                    "basic_dealer_price": 4200,
                    "rsp": 6100,
                    "mrp": 7200,
                    "selling": 5800,
                }
            ],
        },
    )
    assert saved.status_code == 201, saved.text
    product = next(row for row in saved.json()["products"] if row["id"] == product_id)
    assert product["selling"] == 5800
    assert product["rsp"] == 6100
    assert product["mrp"] == 7200
    assert product["basic_dealer_price"] == 4200
    db = SessionLocal()
    try:
        row = db.execute(
            text(
                "SELECT basic_dealer_price, rsp_price, mrp, selling_price "
                "FROM price_version_lines WHERE product_id = :product_id ORDER BY id DESC LIMIT 1"
            ),
            {"product_id": product_id},
        ).one()
        assert float(row.basic_dealer_price) == 4200
        assert float(row.rsp_price) == 6100
        assert float(row.mrp) == 7200
        assert float(row.selling_price) == 5800
    finally:
        db.close()


def test_billing_rejects_a_product_without_a_selling_price() -> None:
    _reset()
    owner = _client()
    created = owner.post("/api/v1/products", json=_product(sku="MIC-BILL-1"))
    product_id = created.json()["products"][0]["id"]
    refused = owner.post(
        "/api/v1/billing/bills",
        json={
            "idempotency_key": "no-selling",
            "phone": "9876500801",
            "name": "Reference price customer",
            "payment_mode": "UPI",
            "paid_amount": 100,
            "lines": [{"product_id": product_id, "quantity": 1, "price": 6100}],
        },
    )
    assert refused.status_code == 422, refused.text
    assert "selling price" in refused.json()["detail"].lower()
    db = SessionLocal()
    try:
        product = db.get(Product, product_id)
        assert product is not None
        assert product.selling_price is None
        assert float(product.rsp_price) == 6100
        assert float(product.mrp) == 7200
    finally:
        db.close()


def test_corporate_customer_and_missing_mobile_can_be_found() -> None:
    dealer_id = _reset()
    owner = _client()
    corporate = owner.post(
        "/api/v1/billing/bills",
        json={
            "idempotency_key": "corp-service",
            "phone": "9876500802",
            "name": "Corporate desk",
            "segment": "Corporate",
            "payment_mode": "UPI",
            "paid_amount": 649,
            "services": [{"name": "Alignment"}],
        },
    )
    assert corporate.status_code == 201, corporate.text
    found = owner.get("/api/v1/billing/customers/9876500802")
    assert found.status_code == 200, found.text
    assert found.json()["segment"] == "Corporate"

    db = SessionLocal()
    try:
        customer = Customer(
            dealer_setup_id=dealer_id,
            name="No mobile customer",
            mobile=None,
            source_customer_id="C00999",
            needs_review=True,
            segment="Private",
        )
        db.add(customer)
        db.flush()
        db.add(
            Vehicle(
                customer_id=customer.id,
                vehicle_no="KL07 REVIEW",
                reg_key="KL07REVIEW",
                model="",
                size="",
                needs_review=True,
            )
        )
        db.commit()
        customer_id = customer.id
    finally:
        db.close()

    searched = owner.get("/api/v1/billing/customer-search", params={"q": "C00999"})
    assert searched.status_code == 200, searched.text
    assert searched.json()["items"][0]["id"] == customer_id
    assert searched.json()["items"][0]["mobile"] is None
    record = owner.get(f"/api/v1/billing/customer-records/{customer_id}")
    assert record.status_code == 200, record.text
    assert record.json()["mobile"] is None
    assert record.json()["needs_review"] is True
    assert record.json()["vehicles"][0]["vehicle_no"] == "KL07 REVIEW"
    assert record.json()["vehicles"][0]["needs_review"] is True
    billed = owner.post(
        "/api/v1/billing/bills",
        json={
            "idempotency_key": "no-mobile-bill",
            "customer_id": customer_id,
            "name": "No mobile customer",
            "segment": "Private",
            "payment_mode": "Cash",
            "paid_amount": 649,
            "services": [{"name": "Alignment"}],
        },
    )
    assert billed.status_code == 201, billed.text
    assert billed.json()["phone"] in (None, "")
