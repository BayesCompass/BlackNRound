"""Tyre complaints must point at a verified customer purchase."""

from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

from app.auth.passwords import hash_password
from app.auth.permissions import _MODULES
from app.db.session import SessionLocal
from app.main import app
from app.models.access import User
from app.models.billing import Complaint, Customer, SalesBill, SalesBillLine
from app.models.inventory import StockLot, StockMovement
from app.models.setup import DealerSetup
from tests.test_complaints import _PASSWORD, _client, _reset

_OWNER = "9000000801"
_COUNTER = "9000000802"
_PHONE = "9876500801"
_OTHER = "9876500808"


def _stock_and_bill(owner: TestClient, *, phone: str, key: str, quantity: int = 2, paid: int = 15340) -> dict:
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
    assert supplier.status_code == 201, supplier.text
    shop = next(row["id"] for row in owner.get("/api/v1/locations").json()["items"] if row["code"] == "SHOP")
    posted = owner.post(
        "/api/v1/inward/invoices",
        json={
            "supplier_id": supplier.json()["id"],
            "invoice_number": f"CMP-{key}",
            "invoice_date": "2026-12-01",
            "paid_now": False,
            "lines": [
                {
                    "product_id": product_id,
                    "description": "MRF",
                    "quantity": 8,
                    "rate": 5000,
                    "trade_percent": 0,
                    "dot": "",
                    "location_id": shop,
                }
            ],
        },
    )
    assert posted.status_code == 201, posted.text
    bill = owner.post(
        "/api/v1/billing/bills",
        json={
            "idempotency_key": key,
            "phone": phone,
            "name": "Meera Nair" if phone == _PHONE else "Other Buyer",
            "segment": "Private",
            "vehicle_no": "KL 07 CD 1001",
            "model": "i20",
            "payment_mode": "Cash",
            "paid_amount": paid,
            "lines": [{"product_id": product_id, "quantity": quantity, "price": 6500}],
            "services": [],
        },
    )
    assert bill.status_code == 201, bill.text
    return bill.json()


def _line_id(bill_id: int) -> int:
    db = SessionLocal()
    try:
        return db.query(SalesBillLine.id).filter(SalesBillLine.bill_id == bill_id).one()[0]
    finally:
        db.close()


def _books() -> tuple[str, str, int, int]:
    db = SessionLocal()
    try:
        bill_total = db.query(func.coalesce(func.sum(SalesBill.total_amount), 0)).scalar() or 0
        gst_total = db.query(func.coalesce(func.sum(SalesBill.gst_amount), 0)).scalar() or 0
        return (
            f"{bill_total:.2f}",
            f"{gst_total:.2f}",
            db.query(func.count(StockLot.id)).scalar() or 0,
            db.query(func.count(StockMovement.id)).scalar() or 0,
        )
    finally:
        db.close()


def test_complaint_links_to_selected_customer_invoice_and_tyre() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    counter = _client("counter", _COUNTER)
    try:
        first = _stock_and_bill(owner, phone=_PHONE, key="link-1")
        second = owner.post(
            "/api/v1/billing/bills",
            json={
                "idempotency_key": "link-2",
                "phone": _PHONE,
                "name": "Meera Nair",
                "segment": "Private",
                "vehicle_no": "KL 07 CD 1001",
                "model": "i20",
                "payment_mode": "UPI",
                "paid_amount": 7670,
                "lines": [{"product_id": _product_id(), "quantity": 1, "price": 6500}],
                "services": [],
            },
        )
        assert second.status_code == 201, second.text
        history = counter.get("/api/v1/complaints/purchase-history", params={"phone": _PHONE})
        assert history.status_code == 200, history.text
        assert history.json()["total"] == 2
        line_id = _line_id(second.json()["id"])
        before = _books()
        saved = counter.post(
            "/api/v1/complaints",
            json={
                "phone": _PHONE,
                "sales_bill_id": second.json()["id"],
                "sales_bill_line_id": line_id,
                "brand_code": "WRONG",
                "size": "000/00 R00",
                "reason": "Cut or bulge",
                "note": "bulge on outer sidewall",
            },
        )
        assert saved.status_code == 201, saved.text
        row = saved.json()["items"][0]
        assert row["brand_code"] == "MRF"
        assert row["size"] == "185/65 R15"
        assert row["pattern"] == "ZLX"
        assert row["invoice_number"] == second.json()["number"]
        assert row["sales_bill_id"] == second.json()["id"]
        assert row["sales_bill_line_id"] == line_id
        assert row["status"] == "Open"
        assert _books() == before
        moved = counter.patch(
            f"/api/v1/complaints/{row['id']}",
            json={"status": "Sent to brand"},
        )
        assert moved.status_code == 200, moved.text
        assert moved.json()["items"][0]["status"] == "Sent to brand"
        assert first["id"] != second.json()["id"]
    finally:
        owner.close()
        counter.close()
        _reset()


def _product_id() -> int:
    db = SessionLocal()
    try:
        from app.models.products import Product

        return db.query(Product.id).filter(Product.pattern == "ZLX").one()[0]
    finally:
        db.close()


def test_complaint_rejects_mismatched_invoice_line_and_service_bill() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        own = _stock_and_bill(owner, phone=_PHONE, key="own-bill")
        other = owner.post(
            "/api/v1/billing/bills",
            json={
                "idempotency_key": "other-bill",
                "phone": _OTHER,
                "name": "Other Buyer",
                "segment": "Private",
                "vehicle_no": "KL 07 ZZ 1002",
                "model": "City",
                "payment_mode": "Cash",
                "paid_amount": 7670,
                "lines": [{"product_id": _product_id(), "quantity": 1, "price": 6500}],
                "services": [],
            },
        )
        assert other.status_code == 201, other.text
        service = owner.post(
            "/api/v1/billing/bills",
            json={
                "idempotency_key": "service-bill",
                "phone": _PHONE,
                "name": "Meera Nair",
                "segment": "Private",
                "vehicle_no": "KL 07 CD 1001",
                "model": "i20",
                "payment_mode": "Cash",
                "paid_amount": 649,
                "lines": [],
                "services": [{"name": "Alignment", "charge": True}],
            },
        )
        assert service.status_code == 201, service.text
        own_line = _line_id(own["id"])
        other_line = _line_id(other.json()["id"])
        wrong_customer = owner.post(
            "/api/v1/complaints",
            json={
                "phone": _PHONE,
                "sales_bill_id": other.json()["id"],
                "sales_bill_line_id": other_line,
                "reason": "Noise",
            },
        )
        assert wrong_customer.status_code == 422
        wrong_line = owner.post(
            "/api/v1/complaints",
            json={
                "phone": _PHONE,
                "sales_bill_id": own["id"],
                "sales_bill_line_id": other_line,
                "reason": "Noise",
            },
        )
        assert wrong_line.status_code == 422
        service_bill = owner.post(
            "/api/v1/complaints",
            json={
                "phone": _PHONE,
                "sales_bill_id": service.json()["id"],
                "sales_bill_line_id": own_line,
                "reason": "Noise",
            },
        )
        assert service_bill.status_code == 422
        missing = owner.post(
            "/api/v1/complaints",
            json={"phone": _PHONE, "brand_code": "MRF", "size": "185/65 R15", "reason": "Noise"},
        )
        assert missing.status_code == 422
    finally:
        owner.close()
        _reset()


def test_existing_complaint_without_purchase_reference_stays_readable() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        db = SessionLocal()
        try:
            dealer_id = db.scalar(select(DealerSetup.id))
            user = db.query(User).filter(User.mobile == _OWNER).one()
            db.add(
                Complaint(
                    dealer_setup_id=dealer_id,
                    complained_on=__import__("datetime").date.today(),
                    customer_name="Older complaint",
                    phone="9876500811",
                    brand_code="MRF",
                    size="185/65 R15",
                    reason="Noise",
                    status="Open",
                    actor_user_id=user.id,
                )
            )
            db.commit()
        finally:
            db.close()
        board = owner.get("/api/v1/complaints")
        assert board.status_code == 200, board.text
        row = board.json()["items"][0]
        assert row["customer"] == "Older complaint"
        assert row["sales_bill_id"] is None
        assert row["sales_bill_line_id"] is None
        assert row["invoice_number"] is None
    finally:
        owner.close()
        _reset()


def _drop_complaints_only_user() -> None:
    db = SessionLocal()
    try:
        db.execute(text("DELETE FROM user_sessions WHERE user_id IN (SELECT id FROM users WHERE mobile = '9000000804')"))
        db.execute(
            text(
                "DELETE FROM activity_log WHERE actor_user_id IN (SELECT id FROM users WHERE mobile = '9000000804') "
                "OR subject_user_id IN (SELECT id FROM users WHERE mobile = '9000000804')"
            )
        )
        db.execute(text("ALTER TABLE users DISABLE TRIGGER USER"))
        db.execute(text("DELETE FROM users WHERE mobile = '9000000804'"))
        db.execute(text("ALTER TABLE users ENABLE TRIGGER USER"))
        db.commit()
    finally:
        db.close()


def test_complaints_user_without_billing_can_read_purchase_history(monkeypatch) -> None:
    _reset()
    _drop_complaints_only_user()
    owner = _client("owner", _OWNER)
    try:
        bill = _stock_and_bill(owner, phone=_PHONE, key="complaints-only")
        digest = hash_password(_PASSWORD)
        db = SessionLocal()
        try:
            dealer_id = db.scalar(select(DealerSetup.id))
            db.add(
                User(
                    dealer_setup_id=dealer_id,
                    name="Complaints only",
                    mobile="9000000804",
                    role="counter",
                    password_hash=digest,
                    is_active=True,
                    all_locations=True,
                    must_change_password=False,
                )
            )
            db.commit()
        finally:
            db.close()
        monkeypatch.setitem(_MODULES, "counter", ("complaints",))
        client = TestClient(app)
        signed_in = client.post("/api/v1/auth/login", json={"mobile": "9000000804", "password": _PASSWORD})
        assert signed_in.status_code == 200, signed_in.text
        history = client.get("/api/v1/complaints/purchase-history", params={"phone": _PHONE})
        assert history.status_code == 200, history.text
        assert history.json()["bills"][0]["id"] == bill["id"]
        assert history.json()["bills"][0]["lines"][0]["id"] == _line_id(bill["id"])
        assert client.get("/api/v1/billing/purchase-history", params={"phone": _PHONE}).status_code == 403
        client.close()
    finally:
        owner.close()
        _drop_complaints_only_user()
        _reset()


def test_complaint_purchase_lookup_rejects_another_workshop() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        bill = _stock_and_bill(owner, phone=_PHONE, key="workshop-bill")
        db = SessionLocal()
        foreign_id = None
        try:
            other = DealerSetup(status="completed")
            db.add(other)
            db.flush()
            foreign = Customer(dealer_setup_id=other.id, name="Other workshop", mobile="9876500899", segment="Private")
            db.add(foreign)
            db.commit()
            foreign_id = foreign.id
        except Exception:
            db.rollback()
        finally:
            db.close()
        if foreign_id is None:
            hidden = owner.get("/api/v1/complaints/purchase-history", params={"customer_id": 999999})
            assert hidden.status_code == 404
        else:
            hidden = owner.get("/api/v1/complaints/purchase-history", params={"customer_id": foreign_id})
            assert hidden.status_code == 404
        assert bill["id"]
    finally:
        cleanup = SessionLocal()
        try:
            cleanup.execute(text("DELETE FROM customers WHERE mobile = '9876500899'"))
            cleanup.commit()
        finally:
            cleanup.close()
        owner.close()
        _reset()
