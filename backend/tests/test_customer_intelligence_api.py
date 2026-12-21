"""Customer intelligence API uses fake sessions and never opens a database."""

from __future__ import annotations

import inspect
from datetime import date

import psycopg
from sqlalchemy.engine import Engine


def _blocked(*_args: object, **_kwargs: object) -> None:
    raise RuntimeError("blocked database connection")


psycopg.connect = _blocked
Engine.connect = _blocked

from fastapi.testclient import TestClient

from app.api.v1.endpoints import billing
from app.auth.dependencies import get_current_user
from app.db.session import get_db
from app.main import app
from app.models.access import User
from app.services.billing_admin import _reg_key
from app.utils.dates import workshop_today
from tests.test_customer_intelligence import (
    FakeSession,
    _bill,
    _customer,
    _line,
    _lot,
    _product,
    _service,
    _shop,
    _vehicle,
)


def _actor(role: str = "owner", workshop_id: int = 1) -> User:
    return User(
        id=1,
        dealer_setup_id=workshop_id,
        name="Intelligence reader",
        mobile="9000000911",
        role=role,
        password_hash="hash",
        is_active=True,
        all_locations=True,
    )


def _client(session: FakeSession, actor: User | None = None) -> TestClient:
    user = actor or _actor()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = lambda: (user, None)
    return TestClient(app)


def _clear() -> None:
    app.dependency_overrides.clear()


def _keys(value: object) -> set[str]:
    found: set[str] = set()
    if isinstance(value, dict):
        for key, item in value.items():
            found.add(str(key))
            found.update(_keys(item))
    elif isinstance(value, list):
        for item in value:
            found.update(_keys(item))
    return found


def test_valid_customer_returns_intelligence() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 6, 1), tyre_count=2)],
        lines=[_line()],
        services=[],
    )
    client = _client(session)
    try:
        response = client.get("/api/v1/billing/customers/20/intelligence")
        assert response.status_code == 200
        body = response.json()
        assert body["customer"]["id"] == 20
        assert body["purchase_summary"]["bill_count"] == 1
        assert body["purchase_frequency"]["bill_count"] == 1
        assert body["brand_preferences"]
        assert body["tyre_sizes"]
        assert body["patterns"]
        assert "repeat_purchases" in body
        assert body["latest_tyre_purchases"]
        assert "vehicles" in body
        assert body["service_history"] == []
        assert body["size_choice"]["size"] == "185/65 R15"
        assert body["size_choice"]["source"]
        assert body["size_choice"]["reason"]
        assert body["insights"]
        assert all(item["evidence"] is not None for item in body["insights"])
        product = body["product_recommendations"][0]
        assert product["selling"] == 6500.0
        assert product["stock"] == 4
        assert product["basis"]
        assert product["reason"]
        assert "evidence" in product
        assert "unavailable_preferred_products" in body
        nitrogen = next(item for item in body["service_recommendations"] if item["name"] == "Nitrogen")
        assert nitrogen["category"] == "billing_determined"
        assert nitrogen["charge"] == "conditional"
        assert nitrogen["basis"] == "bridgestone_rule"
        assert nitrogen["reason"]
        assert nitrogen["evidence"] == []
        assert session.writes == 0
    finally:
        _clear()


def test_unknown_customer_returns_404() -> None:
    client = _client(_shop())
    try:
        response = client.get("/api/v1/billing/customers/999/intelligence")
        assert response.status_code == 404
        assert response.json()["detail"] == "Customer not found."
    finally:
        _clear()


def test_customer_from_another_workshop_returns_404() -> None:
    session = _shop(customers=[_customer(dealer_setup_id=2)])
    client = _client(session, _actor(workshop_id=1))
    try:
        response = client.get("/api/v1/billing/customers/20/intelligence")
        assert response.status_code == 404
        assert response.json()["detail"] == "Customer not found."
    finally:
        _clear()


def test_user_without_billing_permission_is_rejected() -> None:
    client = _client(_shop(), _actor(role="accounts"))
    try:
        response = client.get("/api/v1/billing/customers/20/intelligence")
        assert response.status_code == 403
        assert response.json()["detail"] == "You can't open this."
    finally:
        _clear()


def test_optional_size_overrides_historical_size() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 6, 1), tyre_count=2)],
        lines=[_line(size="185/65 R15")],
        products=[
            _product(),
            _product(id=11, size_id=2, pattern="SecuraDrive", pattern_key="securadrive", selling_price=8000),
        ],
        lots=[_lot(7, 4, 1), _lot(11, 5, 2)],
    )
    client = _client(session)
    try:
        response = client.get(
            "/api/v1/billing/customers/20/intelligence",
            params={"size": "195/55 R16"},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["size_choice"]["size"] == "195/55 R16"
        assert body["size_choice"]["source"] == "selected_size"
        assert body["product_recommendations"]
        assert all(item["size"] == "195/55 R16" for item in body["product_recommendations"])
    finally:
        _clear()


def test_optional_vehicle_restricts_size_and_product_history() -> None:
    session = _shop(
        vehicles=[
            _vehicle(id=1, vehicle_no="KL 99 SY 0020", reg_key="KL99SY0020", size=""),
            _vehicle(id=2, vehicle_no="KL 99 SY 0021", reg_key="KL99SY0021", size=""),
        ],
        bills=[
            _bill(id=1, vehicle_no="KL 99 SY 0020", bill_date=date(2026, 1, 10), tyre_count=2),
            _bill(id=2, number="INV/26-27/0002", vehicle_no="KL 99 SY 0021", bill_date=date(2026, 6, 10), tyre_count=2),
        ],
        lines=[
            _line(id=1, bill_id=1, product_id=7, size="185/65 R15"),
            _line(
                id=2,
                bill_id=2,
                product_id=8,
                brand_code="APL",
                brand_name="Apollo",
                pattern="Amazer",
                size="185/65 R15",
            ),
        ],
    )
    client = _client(session)
    try:
        response = client.get(
            "/api/v1/billing/customers/20/intelligence",
            params={"vehicle_no": "kl 99 sy 0020"},
        )
        assert response.status_code == 200
        assert _reg_key("kl 99 sy 0020") == "KL99SY0020"
        body = response.json()
        assert body["size_choice"]["size"] == "185/65 R15"
        assert body["size_choice"]["source"] == "selected_vehicle_history"
        recommended = {item["product_id"]: item for item in body["product_recommendations"]}
        assert recommended[7]["basis"] == "previous_product"
        assert recommended[8]["basis"] == "catalogue_match"
        assert recommended[8]["evidence"] == []
    finally:
        _clear()


def test_conditional_nitrogen_remains_conditional() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 6, 1), tyre_count=2)],
        lines=[_line(product_id=9, brand_code="BS", brand_name="Bridgestone", pattern="Turanza")],
    )
    client = _client(session)
    try:
        response = client.get("/api/v1/billing/customers/20/intelligence")
        nitrogen = next(item for item in response.json()["service_recommendations"] if item["name"] == "Nitrogen")
        assert nitrogen["charge"] == "conditional"
        assert nitrogen["charge"] != "free"
        assert nitrogen["category"] == "billing_determined"
        assert "actual bill" in nitrogen["reason"]
        assert "already on the current bill" not in nitrogen["reason"]
    finally:
        _clear()


def test_conditional_alignment_and_balancing_remain_conditional() -> None:
    today = workshop_today()
    session = _shop(
        bills=[_bill(bill_date=today, tyre_count=4)],
        lines=[_line(quantity=4)],
    )
    client = _client(session)
    try:
        response = client.get("/api/v1/billing/customers/20/intelligence")
        body = response.json()
        for name in ("Alignment", "Balancing"):
            row = next(item for item in body["service_recommendations"] if item["name"] == name)
            assert row["charge"] == "conditional"
            assert row["charge"] != "free"
            assert row["category"] == "follow_up_eligible"
            assert row["facts"]["final_charge"] == "determined_by_billing"
    finally:
        _clear()


def test_latest_tyre_invoice_returns_all_tyre_lines() -> None:
    session = _shop(
        bills=[_bill(id=2, number="INV/26-27/0200", bill_date=date(2026, 8, 2), tyre_count=4)],
        lines=[
            _line(id=2, bill_id=2, quantity=2),
            _line(id=3, bill_id=2, brand_code="APL", brand_name="Apollo", pattern="Amazer", quantity=2, product_id=8),
        ],
    )
    client = _client(session)
    try:
        response = client.get("/api/v1/billing/customers/20/intelligence")
        lines = response.json()["latest_tyre_purchases"]
        assert [row["line_id"] for row in lines] == [2, 3]
        assert all(row["invoice_number"] == "INV/26-27/0200" for row in lines)
    finally:
        _clear()


def test_intelligence_response_hides_cost_margin_and_contact_fields() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 6, 1), tyre_count=2)],
        lines=[_line()],
        services=[],
    )
    client = _client(session, _actor(role="owner"))
    try:
        body = client.get("/api/v1/billing/customers/20/intelligence").json()
        keys = _keys(body)
        for hidden in ("mobile", "email", "gstin", "customer_gstin", "invoice", "invoice_price", "cost", "margin"):
            assert hidden not in keys
        assert "6100000075" not in str(body)
        assert "chitra@example.test" not in str(body)
        assert "32ABCDE1234F1Z5" not in str(body)
    finally:
        _clear()


def test_service_history_is_labeled_as_service_entries() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 6, 1), tyre_count=2)],
        lines=[_line()],
        services=[_service(name="Alignment", free=False)],
    )
    client = _client(session)
    try:
        history = client.get("/api/v1/billing/customers/20/intelligence").json()["service_history"]
        assert history[0]["name"] == "Alignment"
        assert history[0]["service_entries"] == 1
        assert history[0]["count_basis"] == "service_lines"
    finally:
        _clear()


def test_purchase_history_endpoint_remains_unchanged() -> None:
    source = inspect.getsource(billing.read_purchase_history)
    assert "billing_admin.purchase_history" in source
    assert 'Query(default=None)' in source
    route = next(item for item in billing.router.routes if getattr(item, "path", "") == "/billing/purchase-history")
    assert route.endpoint is billing.read_purchase_history
    assert "GET" in route.methods

    session = FakeSession(customers=[_customer()])
    client = _client(session)
    sentinel = {"bills": [], "page": 1, "unchanged": True}

    def fake_history(db, actor, *, customer_id, phone, page, page_size):
        assert db is session
        assert customer_id == 20
        assert phone is None
        assert page == 1
        assert page_size == 20
        return sentinel

    original = billing.billing_admin.purchase_history
    billing.billing_admin.purchase_history = fake_history
    try:
        response = client.get("/api/v1/billing/purchase-history", params={"customer_id": 20})
        assert response.status_code == 200
        assert response.json() == sentinel
    finally:
        billing.billing_admin.purchase_history = original
        _clear()


def test_recommended_product_is_not_described_as_already_billed() -> None:
    session = _shop(
        bills=[_bill(bill_date=date(2026, 6, 1), tyre_count=2)],
        lines=[_line()],
    )
    client = _client(session)
    try:
        products = client.get("/api/v1/billing/customers/20/intelligence").json()["product_recommendations"]
        assert products
        assert all("current bill" not in item["reason"] for item in products)
    finally:
        _clear()
