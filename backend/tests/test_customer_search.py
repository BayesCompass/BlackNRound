"""Customer search keeps mobiles as strings and puts exact ids first."""

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.auth.passwords import hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.access import User
from app.models.billing import Customer
from app.models.setup import DealerSetup

_OWNER = "9000000811"
_PASSWORD = "search-pass-1"


def _clear() -> None:
    db = SessionLocal()
    try:
        db.execute(text("DELETE FROM customer_payments"))
        db.execute(text("DELETE FROM sales_bill_services"))
        db.execute(text("DELETE FROM sales_bill_lines"))
        db.execute(text("DELETE FROM sales_bills"))
        db.execute(text("DELETE FROM vehicles"))
        db.execute(text("DELETE FROM customers"))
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
                    name="Search owner",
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


def _customer(dealer_id: int, name: str, mobile: str | None, source_id: str | None) -> int:
    db = SessionLocal()
    try:
        row = Customer(
            dealer_setup_id=dealer_id,
            name=name,
            mobile=mobile,
            source_customer_id=source_id,
            segment="Private",
        )
        db.add(row)
        db.commit()
        return row.id
    finally:
        db.close()


def test_ten_digit_mobile_search_does_not_overflow_customer_id() -> None:
    dealer_id = _reset()
    customer_id = _customer(dealer_id, "Chitra Nair", "6100000075", "SYN0075")
    owner = _client()
    try:
        found = owner.get("/api/v1/billing/customer-search", params={"q": "6100000075"})
        assert found.status_code == 200, found.text
        items = found.json()["items"]
        assert items[0]["id"] == customer_id
        assert items[0]["name"] == "Chitra Nair"
        assert items[0]["mobile"] == "6100000075"
        assert items[0]["source_customer_id"] == "SYN0075"

        complaint = owner.get("/api/v1/complaints/customers", params={"q": "6100000075"})
        assert complaint.status_code == 200, complaint.text
        assert complaint.json()["items"][0]["id"] == customer_id

        missing = owner.get("/api/v1/billing/customer-search", params={"q": "6999999999"})
        assert missing.status_code == 200, missing.text
        assert missing.json()["items"] == []
    finally:
        owner.close()
        _clear()


def test_customer_without_mobile_and_name_search_still_work() -> None:
    dealer_id = _reset()
    missing_id = _customer(dealer_id, "Asha Kurup", None, "SYN0001")
    _customer(dealer_id, "Chitra Nair", "6100000075", "SYN0075")
    owner = _client()
    try:
        by_source = owner.get("/api/v1/billing/customer-search", params={"q": "SYN0001"})
        assert by_source.status_code == 200, by_source.text
        assert by_source.json()["items"][0]["id"] == missing_id
        assert by_source.json()["items"][0]["mobile"] is None

        by_name = owner.get("/api/v1/billing/customer-search", params={"q": "Chitra Nair"})
        assert by_name.status_code == 200, by_name.text
        assert by_name.json()["items"][0]["name"] == "Chitra Nair"
        assert by_name.json()["items"][0]["mobile"] == "6100000075"
    finally:
        owner.close()
        _clear()


def test_exact_customer_id_and_source_id_are_listed_first() -> None:
    dealer_id = _reset()
    target_id = _customer(dealer_id, "Zed Exact", "6100000075", "SYN0075")
    needle = str(target_id)
    for index in range(22):
        _customer(
            dealer_id,
            f"Asha Partial {index:02d}",
            f"610001{index:04d}",
            f"P{needle}{index:02d}",
        )
    owner = _client()
    try:
        by_id = owner.get("/api/v1/billing/customer-search", params={"q": needle})
        assert by_id.status_code == 200, by_id.text
        items = by_id.json()["items"]
        assert items[0]["id"] == target_id
        assert items[0]["name"] == "Zed Exact"
        assert len(items) <= 20
        assert any(row["id"] != target_id for row in items)

        by_source = owner.get("/api/v1/billing/customer-search", params={"q": "SYN0075"})
        assert by_source.status_code == 200, by_source.text
        assert by_source.json()["items"][0]["id"] == target_id

        partial = owner.get("/api/v1/billing/customer-search", params={"q": "Asha Partial"})
        assert partial.status_code == 200, partial.text
        assert len(partial.json()["items"]) == 20
        assert all(row["name"].startswith("Asha Partial") for row in partial.json()["items"])
    finally:
        owner.close()
        _clear()
