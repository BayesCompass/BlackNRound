"""Read-only customer purchase history. Does not post or rewrite bills."""

from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

from app.db.session import SessionLocal
from app.models.billing import Customer, CustomerPayment, SalesBill, SalesBillLine, SalesBillService, Vehicle
from app.models.setup import DealerSetup
from tests.test_billing import _bill, _client, _reset, _stocked

_OWNER = "9000000701"
_ACCOUNTS = "9000000704"
_PHONE = "9876500701"


def _history(client: TestClient, **params: object):
    return client.get("/api/v1/billing/purchase-history", params=params)


def _customer_id(mobile: str | None = _PHONE) -> int:
    db = SessionLocal()
    try:
        query = db.query(Customer)
        if mobile is None:
            row = query.filter(Customer.mobile.is_(None), Customer.name == "No Mobile").one()
        else:
            row = query.filter(Customer.mobile == mobile).one()
        return row.id
    finally:
        db.close()


def _snapshot() -> tuple[int, int, int, int, str, str]:
    db = SessionLocal()
    try:
        customer = db.query(Customer).order_by(Customer.id).first()
        bill = db.query(SalesBill).order_by(SalesBill.id).first()
        return (
            db.query(func.count(Customer.id)).scalar() or 0,
            db.query(func.count(SalesBill.id)).scalar() or 0,
            db.query(func.count(SalesBillLine.id)).scalar() or 0,
            db.query(func.count(SalesBillService.id)).scalar() or 0,
            customer.updated_at.isoformat() if customer is not None else "",
            f"{bill.total_amount:.2f}" if bill is not None else "",
        )
    finally:
        db.close()


def test_purchase_history_returns_every_bill_newest_first() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        product_id = _stocked(owner, quantity=8)
        first = owner.post("/api/v1/billing/bills", json=_bill(product_id, idempotency_key="hist-1"))
        second = owner.post(
            "/api/v1/billing/bills",
            json=_bill(
                product_id,
                idempotency_key="hist-2",
                lines=[{"product_id": product_id, "quantity": 1, "price": 6500}],
                paid_amount=7670,
                odometer=43000,
            ),
        )
        assert first.status_code == 201, first.text
        assert second.status_code == 201, second.text
        response = _history(owner, phone=_PHONE)
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["customer"]["mobile"] == _PHONE
        assert body["customer"]["vehicles"][0]["vehicle_no"] == "KL 07 AB 1234"
        assert body["total"] == 2
        assert [row["id"] for row in body["bills"]] == [second.json()["id"], first.json()["id"]]
        latest = body["bills"][0]
        assert latest["number"] == second.json()["number"]
        assert latest["vehicle_no"] == "KL 07 AB 1234"
        assert latest["model"] == "Swift"
        assert latest["odometer"] == 43000
        assert latest["total"] == 7670
        assert latest["payment_mode"] == "UPI"
        assert latest["paid_amount"] == 7670
        assert latest["paid_on"]
        line = latest["lines"][0]
        assert line["brand_name"] == "MRF"
        assert line["pattern"] == "ZLX"
        assert line["size"] == "185/65 R15"
        assert line["quantity"] == 1
        assert line["price"] == 6500
        assert line["gst_rate"] == 18
        assert line["hsn"]
        assert latest["services"] == []
    finally:
        owner.close()
        _reset()


def test_purchase_history_covers_tyre_service_and_mixed_bills() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        product_id = _stocked(owner, quantity=4)
        tyre = owner.post("/api/v1/billing/bills", json=_bill(product_id, idempotency_key="tyre-only"))
        mixed = owner.post(
            "/api/v1/billing/bills",
            json=_bill(
                product_id,
                idempotency_key="mixed",
                lines=[{"product_id": product_id, "quantity": 2, "price": 6500}],
                services=[{"name": "Alignment", "charge": True}],
                paid_amount=15989,
            ),
        )
        service = owner.post(
            "/api/v1/billing/bills",
            json={
                "idempotency_key": "service-only",
                "phone": _PHONE,
                "name": "Anil Kumar",
                "segment": "Private",
                "vehicle_no": "KL 07 AB 1234",
                "model": "Swift",
                "payment_mode": "Cash",
                "paid_amount": 649,
                "lines": [],
                "services": [{"name": "Alignment", "charge": True}],
            },
        )
        assert tyre.status_code == 201, tyre.text
        assert mixed.status_code == 201, mixed.text
        assert service.status_code == 201, service.text
        body = _history(owner, customer_id=_customer_id()).json()
        by_id = {row["id"]: row for row in body["bills"]}
        assert by_id[tyre.json()["id"]]["lines"]
        assert by_id[tyre.json()["id"]]["services"] == []
        assert by_id[service.json()["id"]]["lines"] == []
        assert by_id[service.json()["id"]]["services"][0]["name"] == "Alignment"
        assert by_id[service.json()["id"]]["services"][0]["quantity"] >= 1
        assert by_id[service.json()["id"]]["service_only"] is True
        assert by_id[mixed.json()["id"]]["lines"]
        assert by_id[mixed.json()["id"]]["services"][0]["name"] == "Alignment"
        assert by_id[mixed.json()["id"]]["services"][0]["amount"] == 550
    finally:
        owner.close()
        _reset()


def test_purchase_history_empty_customer_and_lookup_rules() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    accounts = _client("accounts", _ACCOUNTS)
    try:
        db = SessionLocal()
        try:
            dealer_id = db.scalar(select(DealerSetup.id))
            db.add(Customer(dealer_setup_id=dealer_id, name="No Bills", mobile="9876500799", segment="Private"))
            db.add(Customer(dealer_setup_id=dealer_id, name="No Mobile", mobile=None, segment="Private"))
            db.commit()
        finally:
            db.close()
        empty = _history(owner, phone="9876500799")
        assert empty.status_code == 200, empty.text
        assert empty.json()["bills"] == []
        assert empty.json()["total"] == 0
        assert empty.json()["customer"]["name"] == "No Bills"
        missing_mobile = _history(owner, customer_id=_customer_id(None))
        assert missing_mobile.status_code == 200, missing_mobile.text
        assert missing_mobile.json()["customer"]["mobile"] is None
        assert missing_mobile.json()["customer"]["name"] == "No Mobile"
        by_phone = _history(owner, phone="9876500799")
        by_id = _history(owner, customer_id=empty.json()["customer"]["id"])
        assert by_phone.json()["customer"]["id"] == by_id.json()["customer"]["id"]
        assert _history(owner).status_code == 422
        assert _history(owner, phone=_PHONE, customer_id=1).status_code == 422
        assert _history(owner, phone="123").status_code == 422
        assert _history(owner, customer_id=999999).status_code == 404
        assert accounts.get("/api/v1/billing/purchase-history", params={"phone": "9876500799"}).status_code == 403
    finally:
        owner.close()
        accounts.close()
        _reset()


def test_purchase_history_paginates_newest_first() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        product_id = _stocked(owner, quantity=6)
        ids = []
        for index in range(3):
            created = owner.post(
                "/api/v1/billing/bills",
                json=_bill(
                    product_id,
                    idempotency_key=f"page-{index}",
                    lines=[{"product_id": product_id, "quantity": 1, "price": 6500}],
                    paid_amount=7670,
                ),
            )
            assert created.status_code == 201, created.text
            ids.append(created.json()["id"])
        first = _history(owner, phone=_PHONE, page=1, page_size=2).json()
        second = _history(owner, phone=_PHONE, page=2, page_size=2).json()
        assert first["total"] == 3
        assert first["page"] == 1
        assert first["page_size"] == 2
        assert [row["id"] for row in first["bills"]] == [ids[2], ids[1]]
        assert [row["id"] for row in second["bills"]] == [ids[0]]
        assert _history(owner, phone=_PHONE, page=0).status_code == 422
        assert _history(owner, phone=_PHONE, page_size=101).status_code == 422
    finally:
        owner.close()
        _reset()


def test_purchase_history_hides_another_workshop_and_get_is_read_only() -> None:
    _reset()
    owner = _client("owner", _OWNER)
    try:
        product_id = _stocked(owner)
        created = owner.post("/api/v1/billing/bills", json=_bill(product_id))
        assert created.status_code == 201, created.text
        customer_id = _customer_id()
        db = SessionLocal()
        foreign_customer_id = None
        refused = False
        try:
            dealer_id = db.scalar(select(DealerSetup.id))
            other = DealerSetup(status="completed")
            db.add(other)
            db.flush()
            foreign = Customer(dealer_setup_id=other.id, name="Other Workshop", mobile="9876500788", segment="Private")
            db.add(foreign)
            db.commit()
            foreign_customer_id = foreign.id
        except Exception:
            db.rollback()
            refused = True
        finally:
            db.close()
        before = _snapshot()
        own = _history(owner, customer_id=customer_id)
        assert own.status_code == 200, own.text
        assert own.json()["customer"]["id"] == customer_id
        assert all(row["id"] == created.json()["id"] for row in own.json()["bills"])
        if foreign_customer_id is not None:
            hidden = _history(owner, customer_id=foreign_customer_id)
            assert hidden.status_code == 404
            hidden_phone = _history(owner, phone="9876500788")
            assert hidden_phone.status_code == 404
        else:
            assert refused is True
        after = _snapshot()
        assert after == before
        check = SessionLocal()
        try:
            bill = check.get(SalesBill, created.json()["id"])
            assert bill is not None
            assert bill.dealer_setup_id == check.scalar(select(DealerSetup.id))
            assert check.query(func.count(CustomerPayment.id)).scalar() == 1
            assert check.query(func.count(Vehicle.id)).scalar() == 1
        finally:
            check.close()
    finally:
        cleanup = SessionLocal()
        try:
            cleanup.execute(text("DELETE FROM customers WHERE mobile = '9876500788'"))
            cleanup.execute(text("DELETE FROM dealer_setups WHERE singleton_key IS TRUE AND id <> (SELECT MIN(id) FROM dealer_setups)"))
            cleanup.commit()
        except Exception:
            cleanup.rollback()
        finally:
            cleanup.close()
        owner.close()
        _reset()
