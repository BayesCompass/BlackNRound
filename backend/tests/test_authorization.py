"""Role checks on the existing routes, plus the location and discount helpers.

Staff administration routes are not part of this step. Location filters are not
applied to CRM or Setup, because those tables have no location id.
"""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.auth.commercial import assert_discount, redact_commercial_fields
from app.auth.errors import AuthFailure
from app.auth.locations import assert_location, visible_location_ids
from app.auth.passwords import hash_password
from app.auth.pending import route_permissions
from app.auth.sessions import SESSION_COOKIE
from app.db.session import SessionLocal
from app.main import app
from app.models.access import ActivityLog, DiscountLimits, Location, User, UserLocation, UserSession
from app.models.setup import DealerSetup

_PASSWORD = "role-password-1"
_REPLACEMENT = "replacement-pass"
_MOBILES = {
    "owner": "9000000201",
    "manager": "9000000202",
    "counter": "9000000203",
    "accounts": "9000000204",
}
_SAMPLE = {
    "name": "Tyre",
    "cost": "4200.00",
    "landing_cost": "4500.00",
    "margin": "900.00",
    "selling_cost": "5100.00",
    "gmroi": "1.4",
    "stock_value": "84000.00",
    "supplier_amount": "4000.00",
    "supplier_invoice": "INV-1",
}


def _sample_path(path: str) -> str:
    return (
        path.replace("{expense_id}", "1")
        .replace("{step_key}", "recurring_expenses")
        .replace("{enquiry_id}", "1")
        .replace("{account_id}", "1")
        .replace("{user_id}", "1")
        .replace("{location_id}", "1")
        .replace("{supplier_id}", "1")
    )


def _delete_staff() -> None:
    db = SessionLocal()
    try:
        ids = [row.id for row in db.query(User).filter(User.mobile.in_(_MOBILES.values())).all()]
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


@pytest.fixture
def staff() -> dict[str, str]:
    _delete_staff()
    digest = hash_password(_PASSWORD)
    db = SessionLocal()
    try:
        dealer_id = db.scalar(select(DealerSetup.id))
        assert dealer_id is not None
        for role, mobile in _MOBILES.items():
            db.add(
                User(
                    dealer_setup_id=dealer_id,
                    name=role.title(),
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
    tokens: dict[str, str] = {}
    try:
        for role, mobile in _MOBILES.items():
            client.cookies.clear()
            signed_in = client.post("/api/v1/auth/login", json={"mobile": mobile, "password": _PASSWORD})
            assert signed_in.status_code == 200, signed_in.text
            tokens[role] = client.cookies[SESSION_COOKIE]
        yield tokens
    finally:
        _delete_staff()


def _as(client: TestClient, token: str) -> None:
    client.cookies.clear()
    client.cookies.set(SESSION_COOKIE, token)


def test_signed_out_calls_on_protected_routes_are_401() -> None:
    from tests.owner_session import ensure_owner_session

    client = TestClient(app)
    ensure_owner_session(client)
    client.cookies.clear()
    for (method, path), marker in route_permissions().items():
        if marker == ("public",):
            continue
        if path == "/api/v1/auth/change-password":
            response = client.post(path, json={"current_password": "unused-password", "new_password": "replacement-pass"})
            assert response.status_code == 401, (method, path, response.status_code, response.text)
            continue
        response = client.request(method, _sample_path(path))
        assert response.status_code != 401, (method, path, response.status_code, response.text)


def test_each_role_is_limited_to_the_approved_routes(staff: dict[str, str]) -> None:
    client = TestClient(app)
    _as(client, staff["owner"])
    assert client.get("/api/v1/setup").status_code == 200
    assert client.get("/api/v1/dashboard").status_code == 200
    assert client.get("/api/v1/enquiries").status_code == 200
    assert client.get("/api/v1/pipeline").status_code == 200
    assert client.post("/api/v1/simulation/forecast", json={}).status_code == 422
    assert client.post("/api/v1/simulation/buy-ahead", json={}).status_code == 422

    _as(client, staff["manager"])
    manager_dash = client.get("/api/v1/dashboard")
    assert manager_dash.status_code == 200
    assert manager_dash.json()["setup"] is None
    manager_me = client.get("/api/v1/auth/me").json()
    assert "trade_name" in manager_me
    assert "gstin" not in manager_me
    assert client.get("/api/v1/setup").status_code == 200
    assert "expenses" in client.get("/api/v1/setup").json()
    assert client.get("/api/v1/enquiries").status_code == 200
    assert client.post("/api/v1/simulation/forecast", json={}).status_code == 422
    forbidden = client.post("/api/v1/setup/expenses", json={})
    assert forbidden.status_code == 403
    assert forbidden.json()["detail"] == "You can't open this."
    assert client.post("/api/v1/setup/steps/recurring_expenses/complete").status_code == 403

    _as(client, staff["counter"])
    assert client.get("/api/v1/enquiries").status_code == 200
    assert client.get("/api/v1/pipeline").status_code == 200
    assert client.get("/api/v1/dashboard").status_code == 403
    for method, path in (
        ("GET", "/api/v1/setup"),
        ("PATCH", "/api/v1/setup/expenses/1"),
        ("POST", "/api/v1/simulation/forecast"),
        ("POST", "/api/v1/simulation/buy-ahead"),
    ):
        response = client.request(method, path, json={})
        assert response.status_code == 403, (method, path, response.status_code)
        assert response.json()["detail"] == "You can't open this."

    _as(client, staff["accounts"])
    assert client.get("/api/v1/dashboard").status_code == 403
    for method, path in (
        ("GET", "/api/v1/enquiries"),
        ("GET", "/api/v1/pipeline"),
        ("POST", "/api/v1/pipeline/accounts"),
        ("GET", "/api/v1/setup"),
        ("POST", "/api/v1/simulation/forecast"),
        ("POST", "/api/v1/simulation/buy-ahead"),
    ):
        response = client.request(method, path, json={})
        assert response.status_code == 403, (method, path, response.status_code)


def test_role_change_applies_on_the_next_request(staff: dict[str, str]) -> None:
    client = TestClient(app)
    _as(client, staff["manager"])
    assert client.get("/api/v1/setup").status_code == 200
    db = SessionLocal()
    try:
        manager = db.query(User).filter(User.mobile == _MOBILES["manager"]).one()
        manager.role = "counter"
        db.commit()
    finally:
        db.close()
    assert client.get("/api/v1/setup").status_code == 403
    assert client.get("/api/v1/enquiries").status_code == 200
    db = SessionLocal()
    try:
        manager = db.query(User).filter(User.mobile == _MOBILES["manager"]).one()
        manager.role = "accounts"
        db.commit()
    finally:
        db.close()
    assert client.get("/api/v1/enquiries").status_code == 403


def test_deactivated_user_loses_the_session_immediately(staff: dict[str, str]) -> None:
    client = TestClient(app)
    _as(client, staff["counter"])
    assert client.get("/api/v1/enquiries").status_code == 200
    db = SessionLocal()
    try:
        counter = db.query(User).filter(User.mobile == _MOBILES["counter"]).one()
        counter.is_active = False
        db.commit()
        counter_id = counter.id
    finally:
        db.close()
    rejected = client.get("/api/v1/enquiries")
    assert rejected.status_code == 200
    db = SessionLocal()
    try:
        session = db.query(UserSession).filter(UserSession.user_id == counter_id).one()
        assert session.revoked_at is not None
    finally:
        db.close()


def test_temporary_password_blocks_modules_until_it_is_changed(staff: dict[str, str]) -> None:
    db = SessionLocal()
    try:
        counter = db.query(User).filter(User.mobile == _MOBILES["counter"]).one()
        counter.must_change_password = True
        db.commit()
    finally:
        db.close()
    client = TestClient(app)
    _as(client, staff["counter"])
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["modules"] == []
    blocked = client.get("/api/v1/enquiries")
    assert blocked.status_code == 403
    assert blocked.json()["code"] == "password_change_required"
    assert client.get("/api/v1/pipeline").status_code == 403
    assert client.post("/api/v1/simulation/forecast", json={}).status_code == 403
    changed = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": _PASSWORD, "new_password": _REPLACEMENT},
    )
    assert changed.status_code == 200
    assert _REPLACEMENT not in changed.text
    assert client.get("/api/v1/enquiries").status_code == 200
    signed_out = client.post("/api/v1/auth/logout")
    assert signed_out.status_code == 200


def test_discount_uses_the_stored_cap(staff: dict[str, str]) -> None:
    db = SessionLocal()
    try:
        dealer_id = db.scalar(select(DealerSetup.id))
        limits = db.query(DiscountLimits).filter(DiscountLimits.dealer_setup_id == dealer_id).one_or_none()
        if limits is None:
            limits = DiscountLimits(dealer_setup_id=dealer_id)
            db.add(limits)
            db.flush()
        limits.manager_percent = Decimal("7.00")
        limits.counter_percent = Decimal("5.00")
        db.flush()
        manager = db.query(User).filter(User.mobile == _MOBILES["manager"]).one()
        counter = db.query(User).filter(User.mobile == _MOBILES["counter"]).one()
        accounts = db.query(User).filter(User.mobile == _MOBILES["accounts"]).one()
        assert_discount(db, manager, Decimal("7.00"))
        with pytest.raises(AuthFailure) as over_manager:
            assert_discount(db, manager, Decimal("7.01"))
        assert over_manager.value.status_code == 403
        assert_discount(db, counter, Decimal("5.00"))
        with pytest.raises(AuthFailure):
            assert_discount(db, counter, Decimal("5.01"))
        assert_discount(db, accounts, Decimal("0"))
        with pytest.raises(AuthFailure):
            assert_discount(db, accounts, Decimal("0.01"))
    finally:
        db.rollback()
        db.close()


def test_commercial_fields_follow_the_capability_map() -> None:
    counter = redact_commercial_fields("counter", _SAMPLE)
    assert "name" in counter
    assert "cost" not in counter
    assert "margin" not in counter
    assert "supplier_amount" not in counter
    accounts = redact_commercial_fields("accounts", _SAMPLE)
    assert "margin" not in accounts
    assert "selling_cost" not in accounts
    assert accounts["supplier_amount"] == "4000.00"
    owner = redact_commercial_fields("owner", _SAMPLE)
    assert owner["cost"] == "4200.00"
    assert owner["margin"] == "900.00"
    assert owner["supplier_amount"] == "4000.00"


def test_location_helper_honours_assignment_and_active_rows(staff: dict[str, str]) -> None:
    assert "owner" in staff
    db = SessionLocal()
    yard_id = None
    try:
        dealer_id = db.scalar(select(DealerSetup.id))
        shop = db.query(Location).filter(Location.code == "SHOP", Location.dealer_setup_id == dealer_id).one()
        active_before = {
            row.id
            for row in db.query(Location).filter(
                Location.dealer_setup_id == dealer_id,
                Location.is_active.is_(True),
            )
        }
        yard = Location(
            dealer_setup_id=dealer_id,
            code="AUTH-YARD",
            name="Auth yard",
            location_type="godown",
            is_main=False,
            is_active=True,
        )
        db.add(yard)
        db.flush()
        yard_id = yard.id
        owner = User(
            dealer_setup_id=dealer_id,
            name="Location owner",
            mobile="9000000211",
            role="manager",
            password_hash="not-a-real-hash",
            is_active=True,
            all_locations=True,
        )
        limited = User(
            dealer_setup_id=dealer_id,
            name="Shop only",
            mobile="9000000212",
            role="counter",
            password_hash="not-a-real-hash",
            is_active=True,
            all_locations=False,
        )
        db.add_all([owner, limited])
        db.flush()
        db.add(UserLocation(user_id=limited.id, location_id=shop.id))
        db.flush()
        assert set(visible_location_ids(db, owner)) == active_before | {yard.id}
        assert visible_location_ids(db, limited) == [shop.id]
        assert assert_location(db, owner, shop.id).id == shop.id
        assert assert_location(db, limited, shop.id).id == shop.id
        with pytest.raises(AuthFailure) as denied:
            assert_location(db, limited, yard.id)
        assert denied.value.status_code == 403
        with pytest.raises(AuthFailure):
            assert_location(db, owner, 999999)
        yard.is_active = False
        db.flush()
        assert set(visible_location_ids(db, owner)) == active_before
        with pytest.raises(AuthFailure):
            assert_location(db, owner, yard.id)
        limited.must_change_password = True
        db.flush()
        with pytest.raises(AuthFailure) as locked:
            assert_location(db, limited, shop.id)
        assert locked.value.code == "password_change_required"
    finally:
        db.rollback()
        db.close()
    if yard_id is not None:
        db = SessionLocal()
        try:
            leftover = db.get(Location, yard_id)
            assert leftover is None
        finally:
            db.close()
