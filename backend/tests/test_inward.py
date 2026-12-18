"""Supplier invoices, stock lots, payments, and the shared stock totals."""

from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

from app.auth.passwords import hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.access import ActivityLog, Location, User, UserLocation, UserSession
from app.models.inventory import PurchaseInvoice, PurchaseLine, StockLot, StockMovement
from app.models.products import Product
from app.models.settings import Supplier
from app.models.setup import DealerSetup
from app.services.access_admin import location_tyre_count
from app.services.inventory import is_interstate, post_opening_stock, stock_valuation
from app.services.product_cost import landing_cost
from tests.invoice_cleanup import drop_invoice_documents

_OWNER = "9000000601"
_MANAGER = "9000000602"
_COUNTER = "9000000603"
_ACCOUNTS = "9000000604"
_PASSWORD = "inward-pass-1"
_MOBILES = (_OWNER, _MANAGER, _COUNTER, _ACCOUNTS)
_TABLES = (
    "stock_movements",
    "stock_lots",
    "supplier_payments",
    "supplier_credit_notes",
    "purchase_lines",
    "purchase_invoices",
    "cash_expenses",
)


def _reset() -> None:
    db = SessionLocal()
    try:
        ids = [row.id for row in db.query(User).filter(User.mobile.in_(_MOBILES)).all()]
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
        ):
            if table in present:
                db.execute(text(f"DELETE FROM {table}"))
        drop_invoice_documents(db, present)
        for table in _TABLES:
            db.execute(text(f"DELETE FROM {table}"))
        for table in (
            "purchase_order_events",
            "purchase_order_payments",
            "purchase_order_lines",
            "purchase_orders",
            "opening_stock_submissions",
            "order_sequences",
        ):
            if table in present:
                db.execute(text(f"DELETE FROM {table}"))
        db.query(Product).delete(synchronize_session=False)
        db.query(Supplier).filter(Supplier.name.ilike("Inward %")).delete(synchronize_session=False)
        godowns = [row.id for row in db.query(Location.id).filter(Location.name == "Inward godown").all()]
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


def _client(role: str, mobile: str, *, all_locations: bool = True, location_ids: list[int] | None = None) -> TestClient:
    digest = hash_password(_PASSWORD)
    db = SessionLocal()
    try:
        dealer_id = db.scalar(select(DealerSetup.id))
        assert dealer_id is not None
        user = User(
            dealer_setup_id=dealer_id,
            name=f"Inward {role}",
            mobile=mobile,
            role=role,
            password_hash=digest,
            is_active=True,
            all_locations=all_locations,
            must_change_password=False,
        )
        db.add(user)
        db.flush()
        for location_id in location_ids or []:
            db.add(UserLocation(user_id=user.id, location_id=location_id))
        db.commit()
    finally:
        db.close()
    client = TestClient(app)
    signed_in = client.post("/api/v1/auth/login", json={"mobile": mobile, "password": _PASSWORD})
    assert signed_in.status_code == 200, signed_in.text
    return client


def _product(client: TestClient, **overrides: object) -> int:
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
    match = next(row for row in created.json()["products"] if row["pattern"] == body["pattern"] and row["brand_code"] == body["brand_code"])
    return int(match["id"])


def _supplier(client: TestClient, name: str, gstin: str, brands: list[str], credit_days: int = 30) -> int:
    created = client.post(
        "/api/v1/suppliers",
        json={"name": name, "gstin": gstin, "credit_days": credit_days, "brands": brands},
    )
    assert created.status_code == 201, created.text
    return int(created.json()["id"])


def _shop(client: TestClient) -> int:
    listed = client.get("/api/v1/locations")
    assert listed.status_code == 200, listed.text
    return int(next(row["id"] for row in listed.json()["items"] if row["code"] == "SHOP"))


def _invoice(supplier_id: int, product_id: int, location_id: int, **overrides: object) -> dict:
    body = {
        "supplier_id": supplier_id,
        "invoice_number": "MRF/1",
        "invoice_date": "2026-12-01",
        "paid_now": False,
        "lines": [
            {
                "product_id": product_id,
                "description": "MRF ZLX 185/65R15",
                "quantity": 2,
                "rate": 5000,
                "trade_percent": 10,
                "dot": "38/26",
                "location_id": location_id,
            }
        ],
    }
    body.update(overrides)
    return body


def test_interstate_needs_both_state_codes() -> None:
    assert is_interstate("32ABCDE1234F1Z5", "29ABCDE1234F1Z5") is True
    assert is_interstate("32ABCDE1234F1Z5", "32ABCDE1234F1Z5") is False
    assert is_interstate("", "29ABCDE1234F1Z5") is False


def test_line_cost_uses_the_products_formula() -> None:
    landed = landing_cost(
        product_id=1,
        size="185/65 R15",
        invoice=5000,
        selling=0,
        incentive=0,
        incentive_on_bill=False,
        discounts=[{"kind": "trade", "name": "Trade discount", "mode": "on", "value": 10, "unit": "%", "applies_to": "All SKUs", "get_count": 1, "starts_on": None, "ends_on": None}],
        today=date(2026, 12, 1),
    )
    assert landed["bill"] == 4500


def test_posting_creates_a_lot_and_rejects_a_duplicate() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        assert owner.get("/api/v1/inward").json()["kpis"]["open_count"] == 0
        product_id = _product(owner)
        supplier_id = _supplier(owner, "Inward Depot", "32ABCDE1234F1Z5", ["MRF"])
        shop_id = _shop(owner)
        posted = owner.post("/api/v1/inward/invoices", json=_invoice(supplier_id, product_id, shop_id))
        assert posted.status_code == 201, posted.text
        body = posted.json()
        assert "2 tyres posted to stock" in body["message"]
        invoice = body["invoices"][0]
        assert invoice["quantity"] == 2
        assert invoice["taxable"] == 9000
        assert invoice["gst"] == 1620
        assert invoice["total"] == 10620
        assert invoice["status"] == "Due"
        assert invoice["interstate"] is is_interstate(body["home_gstin"], "32ABCDE1234F1Z5")
        db = SessionLocal()
        try:
            assert db.scalar(select(func.count()).select_from(StockLot)) == 1
            lot = db.query(StockLot).one()
            assert lot.source == "purchase"
            assert lot.quantity_received == 2
            assert lot.quantity_unsold == 2
            assert float(lot.unit_cost) == 4500
            assert lot.dot == "38/26"
            movement = db.query(StockMovement).one()
            assert movement.kind == "receipt"
            assert movement.quantity == lot.quantity_unsold
            assert db.scalar(text("SELECT current_database()")) == "black_n_round_pytest"
        finally:
            db.close()
        again = owner.post("/api/v1/inward/invoices", json=_invoice(supplier_id, product_id, shop_id, invoice_number="mrf/1"))
        assert again.status_code == 409
        assert "already has invoice" in again.text
        catalogue = owner.get("/api/v1/products/catalogue")
        assert catalogue.status_code == 200
        row = next(item for item in catalogue.json()["products"] if item["id"] == product_id)
        assert row["stock"] == 2
        assert row["sold_90"] == 0
    finally:
        owner.close()
        _reset()


def test_validation_dot_location_and_brand() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        product_id = _product(owner)
        other = _product(owner, brand_code="APL", pattern="Amazer", size="195/65 R15")
        supplier_id = _supplier(owner, "Inward Depot", "32ABCDE1234F1Z5", ["MRF"])
        both_id = _supplier(owner, "Inward Both", "32ABCDE1234F1Z5", ["MRF", "APL"])
        shop_id = _shop(owner)
        godown = owner.post("/api/v1/locations", json={"name": "Inward godown", "location_type": "godown"})
        assert godown.status_code == 201, godown.text
        godown_id = int(godown.json()["id"])
        bad_qty = owner.post("/api/v1/inward/invoices", json=_invoice(supplier_id, product_id, shop_id, lines=[{
            "product_id": product_id, "quantity": 0, "rate": 100, "trade_percent": 0, "dot": "", "location_id": shop_id,
        }]))
        assert bad_qty.status_code == 422
        assert "at least 1" in bad_qty.text
        bad_dot = owner.post("/api/v1/inward/invoices", json=_invoice(supplier_id, product_id, shop_id, lines=[{
            "product_id": product_id, "quantity": 1, "rate": 100, "trade_percent": 0, "dot": "99/26", "location_id": shop_id,
        }]))
        assert bad_dot.status_code == 422
        assert "38/26" in bad_dot.text
        missing = owner.post("/api/v1/inward/invoices", json=_invoice(supplier_id, 999999, shop_id))
        assert missing.status_code == 404
        mixed = owner.post(
            "/api/v1/inward/invoices",
            json=_invoice(
                both_id,
                product_id,
                shop_id,
                lines=[
                    {"product_id": product_id, "quantity": 1, "rate": 100, "trade_percent": 0, "dot": "", "location_id": shop_id},
                    {"product_id": other, "quantity": 1, "rate": 100, "trade_percent": 0, "dot": "", "location_id": shop_id},
                ],
            ),
        )
        assert mixed.status_code == 422
        assert "one brand" in mixed.text
        wrong_brand = owner.post("/api/v1/inward/invoices", json=_invoice(supplier_id, other, shop_id))
        assert wrong_brand.status_code == 422
        assert "does not sell" in wrong_brand.text
        hidden = owner.post("/api/v1/inward/invoices", json=_invoice(supplier_id, product_id, 999999))
        assert hidden.status_code == 403
        posted = owner.post("/api/v1/inward/invoices", json=_invoice(supplier_id, product_id, godown_id, invoice_number="GD-1"))
        assert posted.status_code == 201, posted.text
        blocked = owner.delete(f"/api/v1/locations/{godown_id}")
        assert blocked.status_code == 409
        assert "tyres" in blocked.text
    finally:
        owner.close()
        _reset()


def test_payment_credit_note_and_history_stay_append_only() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        product_id = _product(owner)
        supplier_id = _supplier(owner, "Inward Depot", "32ABCDE1234F1Z5", ["MRF"])
        shop_id = _shop(owner)
        first = owner.post("/api/v1/inward/invoices", json=_invoice(supplier_id, product_id, shop_id))
        assert first.status_code == 201, first.text
        invoice_id = first.json()["invoices"][0]["id"]
        second = owner.post("/api/v1/inward/invoices", json=_invoice(supplier_id, product_id, shop_id, invoice_number="MRF/2", lines=[{
            "product_id": product_id, "quantity": 4, "rate": 1000, "trade_percent": 0, "dot": "", "location_id": shop_id,
        }]))
        assert second.status_code == 201, second.text
        empty = owner.post(f"/api/v1/inward/invoices/{invoice_id}/payments", json={"amount": 0, "mode": "Cash", "reference": ""})
        assert empty.status_code == 422
        partial = owner.post(f"/api/v1/inward/invoices/{invoice_id}/payments", json={"amount": 620, "mode": "UPI", "reference": "UTR1"})
        assert partial.status_code == 200, partial.text
        paid = next(row for row in partial.json()["invoices"] if row["id"] == invoice_id)
        assert paid["paid"] == 620
        assert paid["balance"] == 10000
        assert paid["quantity"] == 2
        edited = owner.patch(f"/api/v1/inward/invoices/{invoice_id}", json={"invoice_number": "changed"})
        removed = owner.delete(f"/api/v1/inward/invoices/{invoice_id}")
        assert edited.status_code == 404
        assert removed.status_code == 404
        note = owner.post(
            "/api/v1/inward/credit-notes",
            json={
                "supplier_id": supplier_id,
                "reference": "CN-1",
                "reason": "Rate difference",
                "amount": 1180,
                "adjustment": "Against invoice",
                "purchase_invoice_id": invoice_id,
            },
        )
        assert note.status_code == 201, note.text
        saved = next(row for row in note.json()["invoices"] if row["id"] == invoice_id)
        assert saved["paid"] == 1800
        assert note.json()["credit_notes"], note.text
        credit = note.json()["credit_notes"][0]
        assert credit["gst"] > 0
        assert credit["adjustment"] == "Against invoice"
        missing_invoice = owner.post(
            "/api/v1/inward/credit-notes",
            json={"supplier_id": supplier_id, "reason": "Cash discount", "amount": 10, "adjustment": "Against invoice"},
        )
        assert missing_invoice.status_code == 422
        expense = owner.post("/api/v1/inward/expenses", json={"head": "Staff tea & food", "amount": 0, "note": ""})
        assert expense.status_code == 422
        added = owner.post("/api/v1/inward/expenses", json={"head": "Staff tea & food", "amount": 80, "note": "tea"})
        assert added.status_code == 201, added.text
        assert "from cash" in added.json()["message"]
        db = SessionLocal()
        try:
            lots = db.query(StockLot).order_by(StockLot.id).all()
            assert [lot.quantity_received for lot in lots] == [2, 4]
            assert sum(lot.quantity_unsold for lot in lots) == 6
            assert db.query(func.sum(StockMovement.quantity)).scalar() == 6
            first_lot = lots[0]
            assert first_lot.quantity_received == 2
            value = stock_valuation(db, first_lot.dealer_setup_id)
            assert value["quantity"] == 6
            assert value["value"] == 2 * 4500 + 4 * 1000
        finally:
            db.close()
    finally:
        owner.close()
        _reset()


def test_roles_locations_schemes_and_opening_stock() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        product_id = _product(owner)
        supplier_id = _supplier(owner, "Inward Depot", "32ABCDE1234F1Z5", ["MRF"], credit_days=15)
        shop_id = _shop(owner)
        godown = owner.post("/api/v1/locations", json={"name": "Inward godown", "location_type": "godown"})
        godown_id = int(godown.json()["id"])
        counter = _client("counter", _COUNTER)
        denied = counter.get("/api/v1/inward")
        assert denied.status_code == 403
        assert denied.json()["detail"] == "You can't open this."
        counter.close()
        manager = _client("manager", _MANAGER, all_locations=False, location_ids=[shop_id])
        refused = manager.post("/api/v1/inward/invoices", json=_invoice(supplier_id, product_id, godown_id, invoice_number="NO"))
        assert refused.status_code == 403
        allowed = manager.post("/api/v1/inward/invoices", json=_invoice(supplier_id, product_id, shop_id, invoice_number="YES"))
        assert allowed.status_code == 201, allowed.text
        manager.close()
        accounts = _client("accounts", _ACCOUNTS)
        seen = accounts.get("/api/v1/inward")
        assert seen.status_code == 200
        assert seen.json()["invoices"][0]["total"] == 10620
        accounts.close()
        yesterday = date.today() - timedelta(days=1)
        start = yesterday - timedelta(days=10)
        scheme = owner.post(
            "/api/v1/products/schemes",
            json={
                "brand_code": "MRF",
                "name": "Inward volume",
                "starts_on": start.isoformat(),
                "ends_on": yesterday.isoformat(),
                "target_type": "Tyres",
                "target": 2,
                "benefit": "₹ per tyre",
                "benefit_value": 100,
            },
        )
        assert scheme.status_code == 201, scheme.text
        posted = owner.post(
            "/api/v1/inward/invoices",
            json=_invoice(supplier_id, product_id, shop_id, invoice_number="SCH", invoice_date=start.isoformat()),
        )
        assert posted.status_code == 201, posted.text
        catalogue = owner.get("/api/v1/products/catalogue")
        found = next(row for row in catalogue.json()["schemes"] if row["name"] == "Inward volume")
        assert found["achieved"] == 2
        assert found["hit"] is True
        board = owner.get("/api/v1/inward").json()
        assert any(row["reason"] == "Scheme payout" and row["scheme_id"] == found["id"] for row in board["expected"])
        db = SessionLocal()
        try:
            product = db.get(Product, product_id)
            assert product is not None
            post_opening_stock(
                db,
                workshop_id=product.dealer_setup_id,
                product=product,
                location_id=shop_id,
                quantity=3,
                unit_cost=4000,
                dot="36/26",
                received_on=date.today(),
                actor_id=None,
                size="185/65 R15",
            )
            db.commit()
            assert location_tyre_count(db, shop_id) >= 3
            sources = {row[0] for row in db.query(StockLot.source).all()}
            assert sources == {"purchase", "opening"}
        finally:
            db.close()
        stock = owner.get("/api/v1/products/catalogue").json()
        row = next(item for item in stock["products"] if item["id"] == product_id)
        assert row["stock"] >= 5
    finally:
        owner.close()
        _reset()
