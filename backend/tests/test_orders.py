"""Opening stock, purchase orders, customer orders, and order email."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

from app.auth.passwords import hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.access import ActivityLog, Location, User, UserLocation, UserSession
from app.models.inventory import PurchaseInvoice, StockLot, StockMovement
from app.models.products import BrandDiscount, CatalogueBrand, Product
from app.models.settings import Supplier
from app.models.setup import DealerSetup
from tests.invoice_cleanup import drop_invoice_documents
from app.services import orders_admin

_OWNER = "9000000801"
_MANAGER = "9000000802"
_COUNTER = "9000000803"
_ACCOUNTS = "9000000804"
_OWNER_TWO = "9000000805"
_PASSWORD = "orders-pass-1"
_MOBILES = (_OWNER, _MANAGER, _COUNTER, _ACCOUNTS, _OWNER_TWO)


def _reset() -> None:
    db = SessionLocal()
    try:
        present = {
            row[0]
            for row in db.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))
        }
        for table in (
            "sales_order_emails",
            "sales_order_events",
            "sales_order_payments",
            "sales_order_lines",
            "sales_orders",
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
            "supplier_payments",
            "supplier_credit_notes",
            "purchase_lines",
        ):
            if table in present:
                db.execute(text(f"DELETE FROM {table}"))
        drop_invoice_documents(db, present)
        for table in (
            "purchase_invoices",
            "cash_expenses",
            "purchase_order_events",
            "purchase_order_payments",
            "purchase_order_lines",
            "purchase_orders",
            "opening_stock_submissions",
            "order_sequences",
        ):
            if table in present:
                db.execute(text(f"DELETE FROM {table}"))
        ids = [row.id for row in db.query(User).filter(User.mobile.in_(_MOBILES)).all()]
        db.query(Product).delete(synchronize_session=False)
        db.query(Supplier).filter(Supplier.name.ilike("Order %")).delete(synchronize_session=False)
        godowns = [row.id for row in db.query(Location.id).filter(Location.name == "Order godown").all()]
        if godowns:
            db.query(UserLocation).filter(UserLocation.location_id.in_(godowns)).delete(synchronize_session=False)
            db.query(Location).filter(Location.id.in_(godowns)).delete(synchronize_session=False)
        db.execute(text("ALTER TABLE users DISABLE TRIGGER USER"))
        if ids:
            db.query(ActivityLog).filter(
                (ActivityLog.actor_user_id.in_(ids)) | (ActivityLog.subject_user_id.in_(ids))
            ).delete(synchronize_session=False)
            db.query(UserSession).filter(UserSession.user_id.in_(ids)).delete(synchronize_session=False)
            db.query(UserLocation).filter(UserLocation.user_id.in_(ids)).delete(synchronize_session=False)
            db.query(User).filter(User.id.in_(ids)).delete(synchronize_session=False)
        db.execute(text("ALTER TABLE users ENABLE TRIGGER USER"))
        db.commit()
    finally:
        db.close()


def _client(role: str, mobile: str) -> TestClient:
    digest = hash_password(_PASSWORD)
    db = SessionLocal()
    try:
        dealer_id = db.scalar(select(DealerSetup.id))
        assert dealer_id is not None
        db.add(
            User(
                dealer_setup_id=dealer_id,
                name=f"Order {role}",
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
    signed_in = client.post("/api/v1/auth/login", json={"mobile": mobile, "password": _PASSWORD})
    assert signed_in.status_code == 200, signed_in.text
    return client


def _product(client: TestClient, **overrides: object) -> dict:
    body = {
        "brand_code": "MRF",
        "size": "185/65 R15",
        "pattern": "ZLX",
        "load_index": 88,
        "speed_rating": "H",
        "gst_code": "car",
        "invoice": 5000,
        "rsp": 7000,
        "selling": 6500,
    }
    body.update(overrides)
    created = client.post("/api/v1/products", json=body)
    assert created.status_code == 201, created.text
    return next(
        row
        for row in created.json()["products"]
        if row["pattern"] == body["pattern"] and row["brand_code"] == body["brand_code"] and row["size"] == body["size"]
    )


def _supplier(client: TestClient, name: str, brands: list[str]) -> int:
    created = client.post(
        "/api/v1/suppliers",
        json={"name": name, "gstin": "32ABCDE1234F1Z5", "credit_days": 30, "brands": brands},
    )
    assert created.status_code == 201, created.text
    return int(created.json()["id"])


def _shop(client: TestClient) -> int:
    listed = client.get("/api/v1/locations")
    assert listed.status_code == 200, listed.text
    return int(next(row["id"] for row in listed.json()["items"] if row["code"] == "SHOP"))


def test_opening_stock_adds_across_brands_and_dot_batches() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    manager = _client("manager", _MANAGER)
    try:
        mrf = _product(owner)
        apollo = _product(owner, brand_code="APL", pattern="Amazer", size="195/65 R15", selling=7200)
        shop = _shop(owner)
        sheet = owner.get(f"/api/v1/locations/{shop}/opening-stock")
        assert sheet.status_code == 200, sheet.text
        ids = {row["product_id"] for row in sheet.json()["products"]}
        assert mrf["id"] in ids and apollo["id"] in ids
        assert manager.get(f"/api/v1/locations/{shop}/opening-stock").status_code == 403
        saved = owner.post(
            f"/api/v1/locations/{shop}/opening-stock",
            json={
                "idempotency_key": "open-1",
                "lines": [
                    {"product_id": mrf["id"], "quantity": 2, "unit_cost": 4100, "dot": "38/26"},
                    {"product_id": mrf["id"], "quantity": 1, "unit_cost": 4300, "dot": "40/26"},
                    {"product_id": apollo["id"], "quantity": 3, "unit_cost": 3900, "dot": ""},
                    {"product_id": apollo["id"], "quantity": 0, "unit_cost": 1, "dot": ""},
                ],
            },
        )
        assert saved.status_code == 200, saved.text
        body = saved.json()
        assert body["location_quantity"] == 6
        assert body["location_value"] == 2 * 4100 + 4300 + 3 * 3900
        again = owner.post(
            f"/api/v1/locations/{shop}/opening-stock",
            json={
                "idempotency_key": "open-1",
                "lines": [{"product_id": mrf["id"], "quantity": 9, "unit_cost": 4100, "dot": "38/26"}],
            },
        )
        assert again.status_code == 200, again.text
        assert again.json()["replayed"] is True
        assert again.json()["location_quantity"] == 6
        catalogue = owner.get("/api/v1/products/catalogue").json()["products"]
        assert next(row for row in catalogue if row["id"] == mrf["id"])["selling"] == 6500
        assert next(row for row in catalogue if row["id"] == mrf["id"])["stock"] == 3
        locations = owner.get("/api/v1/locations").json()["items"]
        shop_row = next(row for row in locations if row["id"] == shop)
        assert shop_row["tyre_count"] == 6
        db = SessionLocal()
        try:
            assert db.scalar(select(func.count()).select_from(StockLot)) == 3
            assert db.scalar(select(func.count()).select_from(StockMovement)) == 3
            assert db.scalar(text("SELECT current_database()")) == "black_n_round_pytest"
        finally:
            db.close()
        bad = owner.post(
            f"/api/v1/locations/{shop}/opening-stock",
            json={"idempotency_key": "open-bad", "lines": [{"product_id": mrf["id"], "quantity": 1, "unit_cost": 10, "dot": "99/26"}]},
        )
        assert bad.status_code == 422
        missing = owner.post(
            "/api/v1/locations/999999/opening-stock",
            json={"idempotency_key": "open-missing", "lines": [{"product_id": mrf["id"], "quantity": 1, "unit_cost": 10}]},
        )
        assert missing.status_code == 404
        negative = owner.post(
            f"/api/v1/locations/{shop}/opening-stock",
            json={"idempotency_key": "open-neg", "lines": [{"product_id": mrf["id"], "quantity": -1, "unit_cost": 10}]},
        )
        assert negative.status_code == 422
    finally:
        owner.close()
        manager.close()
        _reset()


def test_opening_stock_sheet_landing_cost_isolation_and_rollback() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    counter = _client("counter", _COUNTER)
    accounts = _client("accounts", _ACCOUNTS)
    try:
        mrf = _product(owner)
        apollo = _product(owner, brand_code="APL", pattern="Amazer", size="195/65 R15", selling=7200, invoice=4800)
        ceat = _product(owner, brand_code="CEAT", pattern="Secura", size="165/80 R14", selling=5200, invoice=4000)
        shop = _shop(owner)
        godown = owner.post("/api/v1/locations", json={"name": "Order godown", "location_type": "godown"})
        assert godown.status_code == 201, godown.text
        godown_id = int(godown.json()["id"])
        sheet = owner.get(f"/api/v1/locations/{shop}/opening-stock")
        assert sheet.status_code == 200, sheet.text
        body = sheet.json()
        assert [row["name"] for row in body["brands"]] == ["MRF", "Apollo", "CEAT"]
        assert "Bridgestone" not in [row["name"] for row in body["brands"]]
        mrf_row = next(row for row in body["products"] if row["product_id"] == mrf["id"])
        assert mrf_row["suggested_cost"] == 5000
        assert mrf_row["here_now"] == 0
        assert mrf_row["brand_name"] == "MRF"
        assert counter.get(f"/api/v1/locations/{shop}/opening-stock").status_code == 403
        assert accounts.get(f"/api/v1/locations/{shop}/opening-stock").status_code == 403
        assert counter.post(
            f"/api/v1/locations/{shop}/opening-stock",
            json={"idempotency_key": "counter-open", "lines": [{"product_id": mrf["id"], "quantity": 1, "unit_cost": 10}]},
        ).status_code == 403

        catalogue = owner.get("/api/v1/products/catalogue").json()
        rows = [row for row in catalogue["discounts"] if row["brand_code"] == "MRF" and row["kind"] != "pd"]
        trade = next(row for row in rows if row["kind"] == "trade")
        payload = [
            {
                "id": row["id"],
                "mode": "on" if row["id"] == trade["id"] else row["mode"],
                "value": 10 if row["id"] == trade["id"] else row["value"],
                "applies_to": row["applies_to"],
                "get_count": row["get_count"],
            }
            for row in rows
        ]
        discounted = owner.put("/api/v1/products/brands/MRF/discounts", json={"rows": payload})
        assert discounted.status_code == 200, discounted.text
        landed = owner.get(f"/api/v1/locations/{shop}/opening-stock").json()
        assert next(row for row in landed["products"] if row["product_id"] == mrf["id"])["suggested_cost"] == 4500
        restored = [
            {
                "id": row["id"],
                "mode": row["mode"],
                "value": 0,
                "applies_to": row["applies_to"],
                "get_count": row["get_count"],
            }
            for row in rows
        ]
        assert owner.put("/api/v1/products/brands/MRF/discounts", json={"rows": restored}).status_code == 200

        failed = owner.post(
            f"/api/v1/locations/{shop}/opening-stock",
            json={
                "idempotency_key": "open-rollback",
                "lines": [
                    {"product_id": mrf["id"], "quantity": 2, "unit_cost": 4100, "dot": "38/26"},
                    {"product_id": apollo["id"], "quantity": 1, "unit_cost": 3900, "dot": "99/26"},
                ],
            },
        )
        assert failed.status_code == 422
        db = SessionLocal()
        try:
            assert db.scalar(select(func.count()).select_from(StockLot)) == 0
            assert db.scalar(select(func.count()).select_from(StockMovement)) == 0
            assert db.scalar(text("SELECT current_database()")) == "black_n_round_pytest"
        finally:
            db.close()

        saved = owner.post(
            f"/api/v1/locations/{shop}/opening-stock",
            json={
                "idempotency_key": "open-shop",
                "lines": [
                    {"product_id": mrf["id"], "quantity": 4, "unit_cost": 4100, "dot": "38/26"},
                    {"product_id": apollo["id"], "quantity": 0, "unit_cost": 1, "dot": ""},
                    {"product_id": ceat["id"], "quantity": 1, "unit_cost": 3000, "dot": ""},
                ],
            },
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["location_quantity"] == 5
        assert saved.json()["location_value"] == 4 * 4100 + 3000
        godown_sheet = owner.get(f"/api/v1/locations/{godown_id}/opening-stock").json()
        assert next(row for row in godown_sheet["products"] if row["product_id"] == mrf["id"])["here_now"] == 0
        shop_sheet = owner.get(f"/api/v1/locations/{shop}/opening-stock").json()
        assert next(row for row in shop_sheet["products"] if row["product_id"] == mrf["id"])["here_now"] == 4
        assert next(row for row in shop_sheet["products"] if row["product_id"] == apollo["id"])["here_now"] == 0

        added = owner.post(
            f"/api/v1/locations/{shop}/opening-stock",
            json={
                "idempotency_key": "open-shop-2",
                "lines": [{"product_id": mrf["id"], "quantity": 1, "unit_cost": 4300, "dot": "40/26"}],
            },
        )
        assert added.status_code == 200, added.text
        assert next(row for row in added.json()["products"] if row["product_id"] == mrf["id"])["here_now"] == 5

        db = SessionLocal()
        try:
            lots = db.query(StockLot).filter(StockLot.product_id == mrf["id"]).order_by(StockLot.id).all()
            assert len(lots) == 2
            assert [float(lot.unit_cost) for lot in lots] == [4100, 4300]
            assert [lot.dot for lot in lots] == ["38/26", "40/26"]
            assert all(lot.source == "opening" and lot.purchase_line_id is None and lot.location_id == shop for lot in lots)
            movements = db.query(StockMovement).filter(StockMovement.lot_id.in_([lot.id for lot in lots])).all()
            assert len(movements) == 2
            assert all(row.kind == "opening" and row.note == "Opening stock" for row in movements)
            assert db.scalar(select(func.count()).select_from(PurchaseInvoice)) == 0
        finally:
            db.close()

        fractional = owner.post(
            f"/api/v1/locations/{shop}/opening-stock",
            json={"idempotency_key": "open-frac", "lines": [{"product_id": mrf["id"], "quantity": 1.5, "unit_cost": 10}]},
        )
        assert fractional.status_code == 422

        products = owner.get("/api/v1/products/catalogue").json()["products"]
        assert next(row for row in products if row["id"] == mrf["id"])["stock"] == 5
        dashboard = owner.get("/api/v1/dashboard")
        assert dashboard.status_code == 200, dashboard.text
        assert any("6 tyres" in str(item.get("detail", "")) for item in dashboard.json()["kpis"])
        analytics = owner.get("/api/v1/analytics", params={"tab": "stock", "period": "fy"})
        assert analytics.status_code == 200, analytics.text
        assert analytics.json()["stock"]["tyres"] == 6
        assert analytics.json()["stock"]["bought"] == 0

        billed = owner.post(
            "/api/v1/billing/bills",
            json={
                "idempotency_key": "open-bill-1",
                "phone": "9876500809",
                "name": "Opening buyer",
                "segment": "Private",
                "vehicle_no": "KL 07 AB 8001",
                "model": "Swift",
                "odometer": 12000,
                "payment_mode": "UPI",
                "paid_amount": 15340,
                "lines": [{"product_id": mrf["id"], "quantity": 2, "price": 6500}],
                "services": [],
                "discount_percent": 0,
            },
        )
        assert billed.status_code == 201, billed.text
        after_bill = owner.get(f"/api/v1/locations/{shop}/opening-stock").json()
        assert next(row for row in after_bill["products"] if row["product_id"] == mrf["id"])["here_now"] == 3

        supplier_id = _supplier(owner, "Order Depot", ["MRF"])
        inward = owner.post(
            "/api/v1/inward/invoices",
            json={
                "supplier_id": supplier_id,
                "invoice_number": "OPEN/1",
                "invoice_date": "2026-12-01",
                "paid_now": False,
                "lines": [
                    {
                        "product_id": mrf["id"],
                        "description": "MRF ZLX 185/65R15",
                        "quantity": 2,
                        "rate": 5000,
                        "trade_percent": 0,
                        "dot": "12/26",
                        "location_id": shop,
                    }
                ],
            },
        )
        assert inward.status_code == 201, inward.text
        after_inward = owner.get(f"/api/v1/locations/{shop}/opening-stock").json()
        assert next(row for row in after_inward["products"] if row["product_id"] == mrf["id"])["here_now"] == 5
        stock = owner.get("/api/v1/analytics", params={"tab": "stock", "period": "fy"}).json()["stock"]
        assert stock["bought"] == 2
        assert stock["tyres"] == 6
    finally:
        db = SessionLocal()
        try:
            brand = db.query(CatalogueBrand).filter(CatalogueBrand.code == "MRF").one_or_none()
            if brand is not None:
                db.query(BrandDiscount).filter(BrandDiscount.brand_id == brand.id).update({BrandDiscount.value: 0})
                db.commit()
        finally:
            db.close()
        owner.close()
        counter.close()
        accounts.close()
        _reset()


def test_purchase_orders_receive_through_inward_once() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    counter = _client("counter", _COUNTER)
    try:
        product = _product(owner)
        supplier_id = _supplier(owner, "Order Depot", ["MRF"])
        shop = _shop(owner)
        assert counter.get("/api/v1/orders").status_code == 403
        created = owner.post(
            "/api/v1/orders/purchase",
            json={
                "idempotency_key": "po-1",
                "supplier_id": supplier_id,
                "status": "Placed",
                "lines": [{"product_id": product["id"], "quantity": 4, "unit_cost": 4500}],
            },
        )
        assert created.status_code == 201, created.text
        order = created.json()["order"]
        assert order["number"].startswith(f"PO-{date.today().year}-")
        assert order["outstanding"] == 18000
        replay = owner.post(
            "/api/v1/orders/purchase",
            json={
                "idempotency_key": "po-1",
                "supplier_id": supplier_id,
                "status": "Placed",
                "lines": [{"product_id": product["id"], "quantity": 4, "unit_cost": 4500}],
            },
        )
        assert replay.json()["order"]["id"] == order["id"]
        db = SessionLocal()
        try:
            assert db.scalar(select(func.count()).select_from(StockLot)) == 0
        finally:
            db.close()
        paid = owner.post(
            f"/api/v1/orders/purchase/{order['id']}/payments",
            json={"idempotency_key": "po-pay-1", "amount": 5000, "mode": "Bank transfer", "reference": "UTR1"},
        )
        assert paid.status_code == 200, paid.text
        assert paid.json()["order"]["paid"] == 5000
        assert paid.json()["order"]["outstanding"] == 13000
        again_pay = owner.post(
            f"/api/v1/orders/purchase/{order['id']}/payments",
            json={"idempotency_key": "po-pay-1", "amount": 5000, "mode": "Bank transfer", "reference": "UTR1"},
        )
        assert again_pay.json()["replayed"] is True
        assert again_pay.json()["order"]["paid"] == 5000
        line_id = order["lines"][0]["id"]
        partial = owner.post(
            "/api/v1/inward/invoices",
            json={
                "supplier_id": supplier_id,
                "invoice_number": "PO-INV-1",
                "invoice_date": "2026-12-01",
                "purchase_order_id": order["id"],
                "lines": [
                    {
                        "product_id": product["id"],
                        "quantity": 1,
                        "rate": 5000,
                        "trade_percent": 10,
                        "dot": "38/26",
                        "location_id": shop,
                        "purchase_order_line_id": line_id,
                    }
                ],
            },
        )
        assert partial.status_code == 201, partial.text
        listed = owner.get("/api/v1/orders").json()["purchase_orders"][0]
        assert listed["status"] == "Partially Received"
        assert listed["lines"][0]["received"] == 1
        over = owner.post(
            "/api/v1/inward/invoices",
            json={
                "supplier_id": supplier_id,
                "invoice_number": "PO-INV-2",
                "invoice_date": "2026-12-02",
                "purchase_order_id": order["id"],
                "lines": [
                    {
                        "product_id": product["id"],
                        "quantity": 4,
                        "rate": 5000,
                        "trade_percent": 10,
                        "dot": "38/26",
                        "location_id": shop,
                        "purchase_order_line_id": line_id,
                    }
                ],
            },
        )
        assert over.status_code == 422
        rest = owner.post(
            "/api/v1/inward/invoices",
            json={
                "supplier_id": supplier_id,
                "invoice_number": "PO-INV-3",
                "invoice_date": "2026-12-02",
                "purchase_order_id": order["id"],
                "lines": [
                    {
                        "product_id": product["id"],
                        "quantity": 3,
                        "rate": 5000,
                        "trade_percent": 10,
                        "dot": "39/26",
                        "location_id": shop,
                        "purchase_order_line_id": line_id,
                    }
                ],
            },
        )
        assert rest.status_code == 201, rest.text
        done = owner.get("/api/v1/orders").json()["purchase_orders"][0]
        assert done["status"] == "Received"
        assert done["invoices"]
        db = SessionLocal()
        try:
            assert db.scalar(select(func.count()).select_from(StockLot)) == 2
            assert db.scalar(select(func.coalesce(func.sum(StockLot.quantity_unsold), 0))) == 4
        finally:
            db.close()
        assert owner.get("/api/v1/dashboard").status_code == 200
        assert owner.get("/api/v1/products/catalogue").status_code == 200
    finally:
        owner.close()
        counter.close()
        _reset()


def test_concurrent_purchase_order_numbers_are_unique() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    other = None
    try:
        product = _product(owner)
        supplier_id = _supplier(owner, "Order Depot", ["MRF"])
        other = _client("owner", _OWNER_TWO)

        def place(client: TestClient, key: str) -> str:
            response = client.post(
                "/api/v1/orders/purchase",
                json={
                    "idempotency_key": key,
                    "supplier_id": supplier_id,
                    "status": "Draft",
                    "lines": [{"product_id": product["id"], "quantity": 1, "unit_cost": 1000}],
                },
            )
            assert response.status_code == 201, response.text
            return response.json()["order"]["number"]

        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(place, owner, "po-concurrent-1")
            second = pool.submit(place, other, "po-concurrent-2")
            numbers = [first.result(), second.result()]
        assert len(set(numbers)) == 2
    finally:
        owner.close()
        if other is not None:
            other.close()
        _reset()


def test_customer_orders_payments_email_and_single_bill(monkeypatch) -> None:
    _reset()
    owner = _client("owner", _OWNER)
    accounts = _client("accounts", _ACCOUNTS)
    try:
        product = _product(owner)
        other = _product(owner, pattern="ZVTS", selling=8000)
        shop = _shop(owner)
        opened = owner.post(
            f"/api/v1/locations/{shop}/opening-stock",
            json={
                "idempotency_key": "bill-stock",
                "lines": [
                    {"product_id": product["id"], "quantity": 4, "unit_cost": 4000, "dot": "38/26"},
                    {"product_id": other["id"], "quantity": 2, "unit_cost": 5000, "dot": "38/26"},
                ],
            },
        )
        assert opened.status_code == 200, opened.text
        created = owner.post(
            "/api/v1/orders/sales",
            json={
                "idempotency_key": "so-1",
                "customer_name": "Anil Kumar",
                "phone": "9876500801",
                "email": "anil@example.com",
                "company_name": "Anil Garage",
                "customer_details": "Fleet desk",
                "lines": [
                    {"product_id": product["id"], "quantity": 2, "unit_price": 6500},
                    {"product_id": other["id"], "quantity": 1, "unit_price": 8000},
                ],
            },
        )
        assert created.status_code == 201, created.text
        order = created.json()["order"]
        assert order["number"].startswith(f"SO-{date.today().year}-")
        assert len(order["lines"]) == 2
        assert order["total"] > order["taxable"]
        db = SessionLocal()
        try:
            assert db.scalar(select(func.coalesce(func.sum(StockLot.quantity_unsold), 0))) == 6
        finally:
            db.close()
        replay = owner.post(
            "/api/v1/orders/sales",
            json={
                "idempotency_key": "so-1",
                "customer_name": "Anil Kumar",
                "phone": "9876500801",
                "lines": [{"product_id": product["id"], "quantity": 2, "unit_price": 6500}],
            },
        )
        assert replay.json()["order"]["id"] == order["id"]
        partial = owner.post(
            f"/api/v1/orders/sales/{order['id']}/payments",
            json={"idempotency_key": "so-pay-1", "amount": 1000, "mode": "Cash", "reference": ""},
        )
        assert partial.status_code == 200, partial.text
        assert partial.json()["order"]["status"] == "Partially Paid"
        rest = owner.post(
            f"/api/v1/orders/sales/{order['id']}/payments",
            json={"idempotency_key": "so-pay-2", "amount": partial.json()["order"]["outstanding"], "mode": "UPI", "reference": ""},
        )
        assert rest.json()["order"]["outstanding"] == 0
        assert rest.json()["order"]["status"] == "Confirmed"
        for status in ("Processing", "Ready for Delivery"):
            moved = owner.post(f"/api/v1/orders/sales/{order['id']}/status", json={"status": status})
            assert moved.status_code == 200, moved.text
        history = owner.get("/api/v1/orders").json()["sales_orders"][0]["history"]
        assert any(item["to_status"] == "Ready for Delivery" for item in history)
        unconfigured = owner.post(
            f"/api/v1/orders/sales/{order['id']}/email",
            json={"idempotency_key": "mail-1"},
        )
        assert unconfigured.status_code == 200, unconfigured.text
        assert unconfigured.json()["attempt"]["status"] == "unconfigured"
        assert unconfigured.json()["order"]["email_sent_at"] is None
        assert unconfigured.json()["attempt"]["created_at"]
        again = owner.post(f"/api/v1/orders/sales/{order['id']}/email", json={"idempotency_key": "mail-1"})
        assert again.json()["replayed"] is True
        assert len(again.json()["order"]["emails"]) == 1

        def accept(**_kwargs: str) -> str:
            return "smtp"

        monkeypatch.setattr(orders_admin, "send_mail", accept)
        monkeypatch.setattr(orders_admin, "provider_name", lambda: "smtp")
        sent = owner.post(f"/api/v1/orders/sales/{order['id']}/email", json={"idempotency_key": "mail-2"})
        assert sent.json()["attempt"]["status"] == "sent"
        assert sent.json()["order"]["email_sent_at"]

        def fail(**_kwargs: str) -> str:
            from app.services.email_provider import EmailSendFailed

            raise EmailSendFailed("The mail provider did not accept the message.")

        monkeypatch.setattr(orders_admin, "send_mail", fail)
        failed = owner.post(f"/api/v1/orders/sales/{order['id']}/email", json={"idempotency_key": "mail-3"})
        assert failed.json()["attempt"]["status"] == "failed"
        assert failed.json()["attempt"]["error"]
        assert accounts.post(f"/api/v1/orders/sales/{order['id']}/bill", json={"payment_mode": "Cash"}).status_code == 403
        billed = owner.post(f"/api/v1/orders/sales/{order['id']}/bill", json={"payment_mode": "Cash"})
        assert billed.status_code == 200, billed.text
        assert billed.json()["bill"]["number"].startswith("INV/")
        assert billed.json()["order"]["status"] == "Ready for Delivery"
        assert billed.json()["bill"]["payment_mode"] == "UPI"
        second = owner.post(f"/api/v1/orders/sales/{order['id']}/bill", json={"payment_mode": "Cash"})
        assert second.status_code == 409
        bills = owner.get("/api/v1/billing/bills").json()["items"]
        assert len(bills) == 1
        db = SessionLocal()
        try:
            assert db.scalar(select(func.coalesce(func.sum(StockLot.quantity_unsold), 0))) == 3
        finally:
            db.close()
        assert owner.get("/api/v1/billing").status_code == 200
        assert owner.get("/api/v1/complaints").status_code == 200
        assert owner.get("/api/v1/enquiries").status_code in {200, 403}
        history = owner.get("/api/v1/orders").json()["sales_orders"][0]["emails"]
        assert len(history) == 3
        assert {row["status"] for row in history} == {"unconfigured", "sent", "failed"}
        assert all(row["created_at"] for row in history)
    finally:
        owner.close()
        accounts.close()
        _reset()


def _receive(owner: TestClient, supplier_id: int, order: dict, shop: int, invoice: str, quantity: int) -> object:
    return owner.post(
        "/api/v1/inward/invoices",
        json={
            "supplier_id": supplier_id,
            "invoice_number": invoice,
            "invoice_date": "2026-12-01",
            "purchase_order_id": order["id"],
            "lines": [
                {
                    "product_id": order["lines"][0]["product_id"],
                    "quantity": quantity,
                    "rate": 5000,
                    "trade_percent": 10,
                    "dot": "38/26",
                    "location_id": shop,
                    "purchase_order_line_id": order["lines"][0]["id"],
                }
            ],
        },
    )


def test_purchase_receipt_cancel_and_invoice_payment_stay_separate() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        product = _product(owner)
        supplier_id = _supplier(owner, "Order Depot", ["MRF"])
        shop = _shop(owner)
        created = owner.post(
            "/api/v1/orders/purchase",
            json={
                "idempotency_key": "po-review",
                "supplier_id": supplier_id,
                "status": "Placed",
                "lines": [{"product_id": product["id"], "quantity": 4, "unit_cost": 4500}],
            },
        )
        assert created.status_code == 201, created.text
        order = created.json()["order"]
        paid = owner.post(
            f"/api/v1/orders/purchase/{order['id']}/payments",
            json={"idempotency_key": "po-review-pay", "amount": 2000, "mode": "Bank transfer", "reference": "UTR2"},
        )
        assert paid.status_code == 200, paid.text
        partial = _receive(owner, supplier_id, order, shop, "PO-REV-1", 1)
        assert partial.status_code == 201, partial.text
        duplicate = _receive(owner, supplier_id, order, shop, "PO-REV-1", 1)
        assert duplicate.status_code == 409
        over = _receive(owner, supplier_id, order, shop, "PO-REV-2", 4)
        assert over.status_code == 422
        listed = owner.get("/api/v1/orders").json()["purchase_orders"][0]
        assert listed["status"] == "Partially Received"
        assert listed["lines"][0]["received"] == 1
        assert listed["paid"] == 2000
        blocked = owner.post(f"/api/v1/orders/purchase/{order['id']}/status", json={"status": "Cancelled"})
        assert blocked.status_code == 422
        invoice_id = partial.json()["invoices"][0]["id"]
        invoice_pay = owner.post(
            f"/api/v1/inward/invoices/{invoice_id}/payments",
            json={"amount": 100, "mode": "Bank transfer", "reference": "INV-PAY"},
        )
        assert invoice_pay.status_code == 200, invoice_pay.text
        after = owner.get("/api/v1/orders").json()["purchase_orders"][0]
        assert after["paid"] == 2000
        assert after["lines"][0]["received"] == 1
        db = SessionLocal()
        try:
            assert db.scalar(select(func.coalesce(func.sum(StockLot.quantity_unsold), 0))) == 1
            assert db.scalar(text("SELECT count(*) FROM purchase_order_payments")) == 1
            assert db.scalar(text("SELECT count(*) FROM supplier_payments")) == 1
        finally:
            db.close()
        draft = owner.post(
            "/api/v1/orders/purchase",
            json={
                "idempotency_key": "po-cancel",
                "supplier_id": supplier_id,
                "status": "Placed",
                "lines": [{"product_id": product["id"], "quantity": 1, "unit_cost": 4500}],
            },
        )
        cancel_id = draft.json()["order"]["id"]
        owner.post(
            f"/api/v1/orders/purchase/{cancel_id}/payments",
            json={"idempotency_key": "po-cancel-pay", "amount": 500, "mode": "Cash", "reference": ""},
        )
        cancelled = owner.post(f"/api/v1/orders/purchase/{cancel_id}/status", json={"status": "Cancelled"})
        assert cancelled.status_code == 200, cancelled.text
        assert cancelled.json()["order"]["status"] == "Cancelled"
        assert cancelled.json()["order"]["paid"] == 500
        assert cancelled.json()["order"]["lines"][0]["received"] == 0
        refused = owner.post(
            f"/api/v1/orders/purchase/{cancel_id}/payments",
            json={"idempotency_key": "po-cancel-pay-2", "amount": 100, "mode": "Cash", "reference": ""},
        )
        assert refused.status_code == 422
    finally:
        owner.close()
        _reset()


def test_concurrent_sales_order_numbers_are_unique() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    other = None
    try:
        product = _product(owner)
        other = _client("owner", _OWNER_TWO)

        def place(client: TestClient, key: str, phone: str) -> str:
            response = client.post(
                "/api/v1/orders/sales",
                json={
                    "idempotency_key": key,
                    "customer_name": "Concurrent",
                    "phone": phone,
                    "lines": [{"product_id": product["id"], "quantity": 1, "unit_price": 6500}],
                },
            )
            assert response.status_code == 201, response.text
            return response.json()["order"]["number"]

        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(place, owner, "so-concurrent-1", "9876500811")
            second = pool.submit(place, other, "so-concurrent-2", "9876500812")
            numbers = [first.result(), second.result()]
        assert len(set(numbers)) == 2
    finally:
        owner.close()
        if other is not None:
            other.close()
        _reset()


def test_partial_order_cannot_be_billed_and_email_retry_sends_once(monkeypatch) -> None:
    _reset()
    owner = _client("owner", _OWNER)
    calls = {"count": 0}
    try:
        product = _product(owner)
        shop = _shop(owner)
        opened = owner.post(
            f"/api/v1/locations/{shop}/opening-stock",
            json={
                "idempotency_key": "partial-stock",
                "lines": [{"product_id": product["id"], "quantity": 2, "unit_cost": 4000, "dot": "38/26"}],
            },
        )
        assert opened.status_code == 200, opened.text
        created = owner.post(
            "/api/v1/orders/sales",
            json={
                "idempotency_key": "so-partial",
                "customer_name": "Meera",
                "phone": "9876500821",
                "email": "meera@example.com",
                "lines": [{"product_id": product["id"], "quantity": 1, "unit_price": 6500}],
            },
        )
        order = created.json()["order"]
        partial = owner.post(
            f"/api/v1/orders/sales/{order['id']}/payments",
            json={"idempotency_key": "so-partial-pay", "amount": 1000, "mode": "Cash", "reference": ""},
        )
        assert partial.json()["order"]["outstanding"] > 0
        for status in ("Confirmed", "Processing", "Ready for Delivery"):
            moved = owner.post(f"/api/v1/orders/sales/{order['id']}/status", json={"status": status})
            assert moved.status_code == 200, moved.text
        refused = owner.post(f"/api/v1/orders/sales/{order['id']}/bill", json={"payment_mode": "Cash"})
        assert refused.status_code == 422
        assert owner.get("/api/v1/billing/bills").json()["items"] == []

        def accept(**_kwargs: str) -> str:
            calls["count"] += 1
            return "smtp"

        monkeypatch.setattr(orders_admin, "send_mail", accept)
        monkeypatch.setattr(orders_admin, "provider_name", lambda: "smtp")
        first = owner.post(f"/api/v1/orders/sales/{order['id']}/email", json={"idempotency_key": "mail-once"})
        assert first.json()["attempt"]["status"] == "sent"
        retry = owner.post(f"/api/v1/orders/sales/{order['id']}/email", json={"idempotency_key": "mail-once"})
        assert retry.json()["replayed"] is True
        assert calls["count"] == 1
        resend = owner.post(f"/api/v1/orders/sales/{order['id']}/email", json={"idempotency_key": "mail-again"})
        assert resend.json()["attempt"]["status"] == "sent"
        assert calls["count"] == 2
        assert len(resend.json()["order"]["emails"]) == 2
        db = SessionLocal()
        try:
            assert db.scalar(select(func.coalesce(func.sum(StockLot.quantity_unsold), 0))) == 2
            assert db.scalar(text("SELECT count(*) FROM sales_bills")) == 0
            assert db.scalar(text("SELECT count(*) FROM customer_payments")) == 0
        finally:
            db.close()
    finally:
        owner.close()
        _reset()


def test_order_payments_keep_their_method_on_the_bill() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    accounts = _client("accounts", _ACCOUNTS)
    counter = _client("counter", _COUNTER)
    try:
        product = _product(owner)
        shop = _shop(owner)
        opened = owner.post(
            f"/api/v1/locations/{shop}/opening-stock",
            json={
                "idempotency_key": "pay-stock",
                "lines": [{"product_id": product["id"], "quantity": 5, "unit_cost": 4000, "dot": "38/26"}],
            },
        )
        assert opened.status_code == 200, opened.text
        methods = ["Cash", "UPI", "Card", "Bank Transfer", "Cheque"]
        stored = ["Cash", "UPI", "Card", "Bank transfer", "Cheque"]
        for index, mode in enumerate(methods):
            created = owner.post(
                "/api/v1/orders/sales",
                json={
                    "idempotency_key": f"so-mode-{index}",
                    "customer_name": "Pay Mode",
                    "phone": f"98765009{index:02d}",
                    "lines": [{"product_id": product["id"], "quantity": 1, "unit_price": 6500}],
                },
            )
            assert created.status_code == 201, created.text
            order = created.json()["order"]
            half = round(order["total"] / 2, 2)
            partial = owner.post(
                f"/api/v1/orders/sales/{order['id']}/payments",
                json={"idempotency_key": f"so-mode-pay-{index}-a", "amount": half, "mode": mode, "reference": ""},
            )
            assert partial.status_code == 200, partial.text
            assert partial.json()["order"]["payments"][0]["mode"] == stored[index]
            rest = owner.post(
                f"/api/v1/orders/sales/{order['id']}/payments",
                json={
                    "idempotency_key": f"so-mode-pay-{index}-b",
                    "amount": partial.json()["order"]["outstanding"],
                    "mode": mode,
                    "reference": "",
                },
            )
            assert rest.status_code == 200, rest.text
            assert rest.json()["order"]["outstanding"] == 0
            assert [row["mode"] for row in rest.json()["order"]["payments"]] == [stored[index], stored[index]]
            replay = owner.post(
                f"/api/v1/orders/sales/{order['id']}/payments",
                json={
                    "idempotency_key": f"so-mode-pay-{index}-b",
                    "amount": partial.json()["order"]["outstanding"],
                    "mode": mode,
                    "reference": "",
                },
            )
            assert replay.json()["replayed"] is True
            assert len(replay.json()["order"]["payments"]) == 2
            for status in ("Processing", "Ready for Delivery"):
                moved = owner.post(f"/api/v1/orders/sales/{order['id']}/status", json={"status": status})
                assert moved.status_code == 200, moved.text
            billed = owner.post(f"/api/v1/orders/sales/{order['id']}/bill", json={"payment_mode": "Cash"})
            assert billed.status_code == 200, billed.text
            assert billed.json()["bill"]["payment_mode"] == stored[index]
            assert billed.json()["bill"]["paid_amount"] == order["total"]
            invoice = owner.get(f"/api/v1/billing/bills/{billed.json()['bill']['id']}")
            assert invoice.status_code == 200, invoice.text
            assert invoice.json()["payment_mode"] == stored[index]
        bad = owner.post(
            "/api/v1/orders/sales",
            json={
                "idempotency_key": "so-mode-bad",
                "customer_name": "Pay Mode",
                "phone": "9876500999",
                "lines": [{"product_id": product["id"], "quantity": 1, "unit_price": 6500}],
            },
        )
        refused = owner.post(
            f"/api/v1/orders/sales/{bad.json()['order']['id']}/payments",
            json={"idempotency_key": "so-mode-bad-pay", "amount": 10, "mode": "Wallet", "reference": ""},
        )
        assert refused.status_code == 422
        assert accounts.post(
            f"/api/v1/orders/sales/{bad.json()['order']['id']}/bill",
            json={"payment_mode": "Cheque"},
        ).status_code == 403
        assert counter.post(
            f"/api/v1/orders/sales/{bad.json()['order']['id']}/payments",
            json={"idempotency_key": "so-mode-counter", "amount": 10, "mode": "Cheque", "reference": ""},
        ).status_code == 403
        db = SessionLocal()
        try:
            from app.models.billing import CustomerPayment, SalesBill

            bills = db.query(SalesBill).order_by(SalesBill.id).all()
            payments = db.query(CustomerPayment).order_by(CustomerPayment.id).all()
            assert [row.payment_mode for row in bills] == stored
            assert [row.mode for row in payments] == stored
            assert len(bills) == 5
            assert len(payments) == 5
        finally:
            db.close()
    finally:
        owner.close()
        accounts.close()
        counter.close()
        _reset()

