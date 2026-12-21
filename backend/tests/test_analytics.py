"""Analytics reads bills, stock, purchases, complaints, and schemes. It does not invent figures."""

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.auth.passwords import hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.access import User
from app.models.billing import SalesBill
from app.models.setup import DealerSetup
from tests.invoice_cleanup import drop_invoice_documents
from app.utils.dates import workshop_today

_OWNER = "9000000901"
_MANAGER = "9000000902"
_COUNTER = "9000000903"
_ACCOUNTS = "9000000904"
_PASSWORD = "analytics-pass-1"
_MOBILES = (_OWNER, _MANAGER, _COUNTER, _ACCOUNTS)


def _reset() -> None:
    db = SessionLocal()
    try:
        present = {row[0] for row in db.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))}
        for table in (
            "analytics_call_logs",
            "complaint_events",
            "complaints",
            "lost_sales",
            "customer_payments",
            "sales_bill_services",
            "sales_bill_lines",
            "sales_bills",
            "vehicles",
            "customers",
            "stock_movements",
            "stock_lots",
            "purchase_lines",
        ):
            if table in present:
                db.execute(text(f"DELETE FROM {table}"))
        drop_invoice_documents(db, present)
        for table in (
            "purchase_invoices",
            "schemes",
        ):
            if table in present:
                db.execute(text(f"DELETE FROM {table}"))
        db.execute(text("DELETE FROM suppliers WHERE name = 'Analytics Depot'"))
        db.execute(
            text(
                """
                DELETE FROM price_version_lines
                WHERE product_id IN (
                    SELECT products.id FROM products
                    JOIN catalogue_brands ON catalogue_brands.id = products.brand_id
                    WHERE catalogue_brands.code = 'MRF' AND products.pattern = 'ZLX'
                )
                """
            )
        )
        db.execute(
            text(
                """
                DELETE FROM products
                WHERE pattern = 'ZLX'
                  AND brand_id IN (SELECT id FROM catalogue_brands WHERE code = 'MRF')
                """
            )
        )
        ids = [row.id for row in db.query(User).filter(User.mobile.in_(_MOBILES)).all()]
        db.execute(text("ALTER TABLE users DISABLE TRIGGER USER"))
        if ids:
            db.execute(text("DELETE FROM activity_log WHERE actor_user_id = ANY(:ids) OR subject_user_id = ANY(:ids)"), {"ids": ids})
            db.execute(text("DELETE FROM user_sessions WHERE user_id = ANY(:ids)"), {"ids": ids})
            db.execute(text("DELETE FROM user_locations WHERE user_id = ANY(:ids)"), {"ids": ids})
            db.query(User).filter(User.id.in_(ids)).delete(synchronize_session=False)
        db.execute(text("ALTER TABLE users ENABLE TRIGGER USER"))
        db.commit()
    finally:
        db.close()


def _client(role: str, mobile: str) -> TestClient:
    digest = hash_password(_PASSWORD)
    db = SessionLocal()
    try:
        dealer_id = db.query(DealerSetup.id).scalar()
        db.add(
            User(
                dealer_setup_id=dealer_id,
                name=f"Analytics {role}",
                mobile=mobile,
                role=role,
                password_hash=digest,
                is_active=True,
                all_locations=True,
                must_change_password=False,
            )
        )
        db.commit()
    finally:
        db.close()
    client = TestClient(app)
    signed = client.post("/api/v1/auth/login", json={"mobile": mobile, "password": _PASSWORD})
    assert signed.status_code == 200, signed.text
    return client


def _stocked(owner: TestClient) -> int:
    created = owner.post(
        "/api/v1/products",
        json={
            "brand_code": "MRF",
            "size": "185/65 R15",
            "pattern": "ZLX",
            "load_index": 88,
            "speed_rating": "H",
            "gst_code": "car",
            "invoice": 5000,
            "rsp": 7000,
            "selling": 6500,
        },
    )
    assert created.status_code == 201, created.text
    product_id = int(
        next(row["id"] for row in created.json()["products"] if row["pattern"] == "ZLX" and row["brand_code"] == "MRF")
    )
    supplier = owner.post(
        "/api/v1/suppliers",
        json={"name": "Analytics Depot", "gstin": "32ABCDE1234F1Z5", "credit_days": 30, "brands": ["MRF"]},
    )
    assert supplier.status_code == 201, supplier.text
    shop = next(row["id"] for row in owner.get("/api/v1/locations").json()["items"] if row["code"] == "SHOP")
    posted = owner.post(
        "/api/v1/inward/invoices",
        json={
            "supplier_id": supplier.json()["id"],
            "invoice_number": f"AN-{product_id}",
            "invoice_date": workshop_today().isoformat(),
            "paid_now": False,
            "lines": [
                {
                    "product_id": product_id,
                    "description": "MRF ZLX",
                    "quantity": 6,
                    "rate": 5000,
                    "trade_percent": 0,
                    "dot": "38/26",
                    "location_id": shop,
                }
            ],
        },
    )
    assert posted.status_code == 201, posted.text
    return product_id


def test_empty_analytics_and_role_limits() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    counter = _client("counter", _COUNTER)
    accounts = _client("accounts", _ACCOUNTS)
    try:
        empty = owner.get("/api/v1/analytics", params={"tab": "sales", "period": "fy"})
        assert empty.status_code == 200, empty.text
        body = empty.json()
        assert body["tab"] == "sales"
        assert body["period"]["key"] == "fy"
        assert body["sales"]["tyres"] == 0
        assert body["sales"]["tyre_sales"] == 0
        assert body["sales"]["collected"] == 0
        assert body["empty"] is True
        stock = counter.get("/api/v1/analytics", params={"tab": "stock"})
        assert stock.status_code == 200, stock.text
        assert stock.json()["see_cost"] is False
        assert "stock_value" not in stock.json()["stock"]
        assert counter.get("/api/v1/analytics", params={"tab": "profit"}).status_code == 403
        assert accounts.get("/api/v1/analytics", params={"tab": "customers"}).status_code == 403
        assert accounts.get("/api/v1/analytics", params={"tab": "stock"}).status_code == 200
        bad = owner.get("/api/v1/analytics", params={"tab": "sales", "period": "custom", "start": "2026-12-10", "end": "2026-12-01"})
        assert bad.status_code == 422
    finally:
        owner.close()
        counter.close()
        accounts.close()
        _reset()


def test_sales_stock_service_and_date_boundaries_reconcile() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    manager = _client("manager", _MANAGER)
    try:
        product_id = _stocked(owner)
        created = owner.post(
            "/api/v1/billing/bills",
            json={
                "idempotency_key": "analytics-bill-1",
                "phone": "9876500901",
                "name": "Analytics Customer",
                "segment": "Private",
                "vehicle_no": "KL 07 AN 1001",
                "payment_mode": "UPI",
                "paid_amount": 7670,
                "lines": [{"product_id": product_id, "quantity": 1, "price": 6500}],
                "services": [{"name": "Alignment", "charge": 0}],
                "discount_percent": 0,
            },
        )
        assert created.status_code == 201, created.text
        lost = owner.post(
            "/api/v1/billing/lost-sales",
            json={"phone": "9876500902", "name": "Lost", "size": "185/65 R15", "quantity": 2, "reason": "Size out of stock"},
        )
        assert lost.status_code == 201, lost.text
        db = SessionLocal()
        try:
            from app.models.billing import SalesBillLine

            line_id = db.query(SalesBillLine.id).filter(SalesBillLine.bill_id == created.json()["id"]).one()[0]
        finally:
            db.close()
        missing_purchase = owner.post(
            "/api/v1/complaints",
            json={
                "phone": "9876500901",
                "brand_code": "MRF",
                "size": "185/65 R15",
                "reason": "Noise",
            },
        )
        assert missing_purchase.status_code == 422, missing_purchase.text
        complaint = owner.post(
            "/api/v1/complaints",
            json={
                "phone": "9876500901",
                "sales_bill_id": created.json()["id"],
                "sales_bill_line_id": line_id,
                "reason": "Noise",
                "note": "",
            },
        )
        assert complaint.status_code == 201, complaint.text

        today = workshop_today()
        month_start = today.replace(day=1)
        sales = owner.get("/api/v1/analytics", params={"tab": "sales", "period": "mtd"})
        assert sales.status_code == 200, sales.text
        body = sales.json()
        assert body["sales"]["tyres"] == 1
        assert body["sales"]["tyre_sales"] == 6500
        assert body["sales"]["bills"] == 1
        assert body["sales"]["collected"] == 7670
        assert body["sales"]["gst"] == 1170
        assert sum(row["tyres"] for row in body["sales"]["by_brand"]) == 1
        assert sum(row["sales"] for row in body["sales"]["by_brand"]) == 6500
        assert body["sales"]["tyre_sales"] != body["sales"]["collected"]
        assert body["sales"]["lost"][0]["reason"] == "Size out of stock"

        db = SessionLocal()
        try:
            bill = db.query(SalesBill).filter(SalesBill.phone == "9876500901").one()
            bill.bill_date = month_start - timedelta(days=1)
            db.commit()
        finally:
            db.close()
        outside = owner.get(
            "/api/v1/analytics",
            params={"tab": "sales", "period": "custom", "start": month_start.isoformat(), "end": today.isoformat()},
        )
        assert outside.json()["sales"]["tyres"] == 0
        inside = owner.get(
            "/api/v1/analytics",
            params={
                "tab": "sales",
                "period": "custom",
                "start": (month_start - timedelta(days=1)).isoformat(),
                "end": (month_start - timedelta(days=1)).isoformat(),
            },
        )
        assert inside.json()["sales"]["tyres"] == 1
        assert inside.json()["sales"]["tyre_sales"] == 6500

        stock = manager.get("/api/v1/analytics", params={"tab": "stock", "period": "fy"})
        assert stock.status_code == 200, stock.text
        held = stock.json()["stock"]
        assert held["tyres"] == 5
        assert held["stock_value"] == 25000
        assert held["bought"] == 6
        assert held["sold"] == 1
        assert held["skus"][0]["total"] == 5

        profit = owner.get("/api/v1/analytics", params={"tab": "profit", "period": "fy"})
        assert profit.status_code == 200, profit.text
        brand = next(row for row in profit.json()["profit"]["brands"] if row["brand_code"] == "MRF")
        assert brand["units"] == 1
        assert brand["sales"] == 6500
        assert brand["bill_margin"] == 1500

        service = owner.get("/api/v1/analytics", params={"tab": "service", "period": "fy"})
        assert service.status_code == 200, service.text
        assert service.json()["service"]["jobs"] >= 1

        customers = owner.get("/api/v1/analytics", params={"tab": "customers", "period": "fy"})
        assert customers.status_code == 200, customers.text
        assert customers.json()["customers"]["customers"] == 1
        assert customers.json()["customers"]["new"] == 1
        assert customers.json()["complaints"]["count"] == 1
    finally:
        owner.close()
        manager.close()
        _reset()


def test_call_outcome_and_scheme_progress() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        product_id = _stocked(owner)
        owner.post(
            "/api/v1/billing/lost-sales",
            json={"phone": "9876500911", "name": "Waiting", "size": "185/65 R15", "quantity": 1, "reason": "Size out of stock"},
        )
        calls = owner.get("/api/v1/analytics", params={"tab": "customers", "period": "fy"})
        assert calls.status_code == 200, calls.text
        due = calls.json()["customers"]["to_call"]
        assert due
        logged = owner.post(
            "/api/v1/analytics/calls",
            json={"call_key": due[0]["call_key"], "outcome": "Interested"},
        )
        assert logged.status_code == 200, logged.text
        again = owner.get("/api/v1/analytics", params={"tab": "customers", "period": "fy"})
        assert again.json()["customers"]["to_call"][0]["outcome"] == "Interested"
        scheme = owner.post(
            "/api/v1/products/schemes",
            json={
                "brand_code": "MRF",
                "name": "December tyres",
                "starts_on": workshop_today().replace(day=1).isoformat(),
                "ends_on": workshop_today().isoformat(),
                "target_type": "Tyres",
                "target": 10,
                "benefit": "₹ per tyre",
                "benefit_value": 100,
                "gift": "",
                "last_year_achieved": 0,
            },
        )
        assert scheme.status_code == 201, scheme.text
        profit = owner.get("/api/v1/analytics", params={"tab": "profit", "period": "mtd"})
        assert profit.status_code == 200, profit.text
        assert profit.json()["profit"]["schemes"][0]["achieved"] == 6
        assert product_id
    finally:
        owner.close()
        _reset()
