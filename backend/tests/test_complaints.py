"""Complaint registration, status, and the per-100-tyres rate from real sales."""

from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.auth.passwords import hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.access import ActivityLog, User, UserLocation, UserSession
from app.models.products import Product
from app.models.settings import Supplier
from app.models.setup import DealerSetup
from tests.invoice_cleanup import drop_invoice_documents

_OWNER = "9000000801"
_COUNTER = "9000000802"
_ACCOUNTS = "9000000803"
_PASSWORD = "complaint-pass-1"
_MOBILES = (_OWNER, _COUNTER, _ACCOUNTS)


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
        db.query(Supplier).filter(Supplier.name.ilike("Complaint %")).delete(synchronize_session=False)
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
                name=f"Complaint {role}",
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


def test_empty_complaints_board_does_not_invent_rates() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    accounts = _client("accounts", _ACCOUNTS)
    try:
        board = owner.get("/api/v1/complaints")
        assert board.status_code == 200, board.text
        body = board.json()
        assert body["open"] == 0
        assert body["sent_to_brand"] == 0
        assert body["resolved"] == 0
        assert body["items"] == []
        assert body["sales_recorded"] is False
        assert all(row["per_100"] is None for row in body["rates"])
        assert accounts.get("/api/v1/complaints").status_code == 403
        assert accounts.post(
            "/api/v1/complaints",
            json={"phone": "9876500801", "brand_code": "MRF", "size": "185/65 R15", "reason": "Noise"},
        ).status_code == 403
        assert accounts.patch("/api/v1/complaints/1", json={"status": "Resolved", "resolution": "No"}).status_code == 403
    finally:
        owner.close()
        accounts.close()
        _reset()


def test_register_update_and_rate_follow_real_sales() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    counter = _client("counter", _COUNTER)
    try:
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
        product_id = next(row["id"] for row in created.json()["products"] if row["pattern"] == "ZLX")
        supplier = owner.post(
            "/api/v1/suppliers",
            json={"name": "Complaint Depot", "gstin": "32ABCDE1234F1Z5", "credit_days": 30, "brands": ["MRF"]},
        )
        shop = next(row["id"] for row in owner.get("/api/v1/locations").json()["items"] if row["code"] == "SHOP")
        posted = owner.post(
            "/api/v1/inward/invoices",
            json={
                "supplier_id": supplier.json()["id"],
                "invoice_number": "CMP-1",
                "invoice_date": "2026-12-01",
                "paid_now": False,
                "lines": [
                    {
                        "product_id": product_id,
                        "description": "MRF",
                        "quantity": 4,
                        "rate": 5000,
                        "trade_percent": 0,
                        "dot": "",
                        "location_id": shop,
                    }
                ],
            },
        )
        assert posted.status_code == 201, posted.text
        bill = counter.post(
            "/api/v1/billing/bills",
            json={
                "idempotency_key": "complaint-sale",
                "phone": "9876500801",
                "name": "Meera Nair",
                "segment": "Private",
                "vehicle_no": "KL 07 CD 1001",
                "model": "i20",
                "payment_mode": "Cash",
                "paid_amount": 30680,
                "lines": [{"product_id": product_id, "quantity": 4, "price": 6500}],
                "services": [],
            },
        )
        assert bill.status_code == 201, bill.text
        db = SessionLocal()
        try:
            from app.models.billing import SalesBillLine

            line_id = db.query(SalesBillLine.id).filter(SalesBillLine.bill_id == bill.json()["id"]).one()[0]
        finally:
            db.close()
        saved = counter.post(
            "/api/v1/complaints",
            json={
                "phone": "9876500801",
                "sales_bill_id": bill.json()["id"],
                "sales_bill_line_id": line_id,
                "brand_code": "MRF",
                "size": "185/65 R15",
                "reason": "Cut or bulge",
                "note": "bulge on outer sidewall",
            },
        )
        assert saved.status_code == 201, saved.text
        row = saved.json()["items"][0]
        assert row["customer"] == "Meera Nair"
        assert row["vehicle"] == "KL 07 CD 1001"
        assert row["status"] == "Open"
        assert saved.json()["open"] == 1
        rate = next(item for item in saved.json()["rates"] if item["brand_code"] == "MRF")
        assert rate["complaints"] == 1
        assert rate["tyres_sold"] == 4
        assert rate["per_100"] == 25
        moved = counter.patch(
            f"/api/v1/complaints/{row['id']}",
            json={"status": "Resolved", "resolution": "Replaced under warranty"},
        )
        assert moved.status_code == 200, moved.text
        closed = moved.json()["items"][0]
        assert closed["status"] == "Resolved"
        assert closed["resolution"] == "Replaced under warranty"
        assert moved.json()["resolved"] == 1
        assert moved.json()["open"] == 0
        db = SessionLocal()
        try:
            from app.models.billing import ComplaintEvent

            events = db.query(ComplaintEvent).filter(ComplaintEvent.complaint_id == row["id"]).order_by(ComplaintEvent.id).all()
            assert [event.status for event in events] == ["Open", "Resolved"]
            assert events[1].resolution == "Replaced under warranty"
        finally:
            db.close()
        bad = counter.post(
            "/api/v1/complaints",
            json={"phone": "12", "brand_code": "MRF", "size": "185/65 R15", "reason": "Noise"},
        )
        assert bad.status_code == 422
        unknown = counter.post(
            "/api/v1/complaints",
            json={"phone": "9876500801", "brand_code": "MRF", "size": "185/65 R15", "reason": "Flat"},
        )
        assert unknown.status_code == 422
    finally:
        owner.close()
        counter.close()
        _reset()
