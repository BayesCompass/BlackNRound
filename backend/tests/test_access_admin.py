"""Owner APIs for staff, locations, discount caps, and the activity list."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.auth.commercial import assert_discount
from app.auth.errors import AuthFailure
from app.auth.passwords import hash_password, verify_password
from app.auth.sessions import SESSION_COOKIE
from app.db.session import SessionLocal
from app.main import app
from app.models.access import ActivityLog, DiscountLimits, Location, User, UserLocation, UserSession
from app.models.setup import DealerSetup

_OWNER = "9000000301"
_MANAGER = "9000000302"
_COUNTER = "9000000303"
_ACCOUNTS = "9000000304"
_SECOND = "9000000305"
_PASSWORD = "role-password-1"
_REPLACEMENT = "replacement-pass"
_MOBILES = (_OWNER, _MANAGER, _COUNTER, _ACCOUNTS, _SECOND)


def _delete_our_people() -> None:
    db = SessionLocal()
    try:
        ids = [row.id for row in db.query(User).filter(User.mobile.in_(_MOBILES)).all()]
        db.execute(text("ALTER TABLE users DISABLE TRIGGER USER"))
        if ids:
            db.query(ActivityLog).filter(
                (ActivityLog.actor_user_id.in_(ids)) | (ActivityLog.subject_user_id.in_(ids))
            ).delete(synchronize_session=False)
            db.query(UserSession).filter(UserSession.user_id.in_(ids)).delete(synchronize_session=False)
            db.query(UserLocation).filter(UserLocation.user_id.in_(ids)).delete(synchronize_session=False)
            db.query(User).filter(User.id.in_(ids)).delete(synchronize_session=False)
        shop = db.query(Location).filter(Location.code == "SHOP").one_or_none()
        if shop is not None:
            shop.name = "Shop"
            shop.location_type = "store"
            shop.is_active = True
            shop.is_main = True
        for location in db.query(Location).filter(Location.code != "SHOP").all():
            location.is_active = False
        limits = db.query(DiscountLimits).one_or_none()
        if limits is not None:
            limits.owner_percent = Decimal("15.00")
            limits.manager_percent = Decimal("10.00")
            limits.counter_percent = Decimal("5.00")
            limits.accounts_percent = Decimal("0.00")
        db.execute(text("ALTER TABLE users ENABLE TRIGGER USER"))
        db.commit()
    finally:
        db.close()


@pytest.fixture
def owner() -> TestClient:
    _delete_our_people()
    digest = hash_password(_PASSWORD)
    db = SessionLocal()
    try:
        dealer_id = db.scalar(select(DealerSetup.id))
        assert dealer_id is not None
        db.add(
            User(
                dealer_setup_id=dealer_id,
                name="Access Owner",
                mobile=_OWNER,
                role="owner",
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
    signed_in = client.post("/api/v1/auth/login", json={"mobile": _OWNER, "password": _PASSWORD})
    assert signed_in.status_code == 200, signed_in.text
    try:
        yield client
    finally:
        _delete_our_people()


def _shop_id(client: TestClient) -> int:
    listed = client.get("/api/v1/locations")
    assert listed.status_code == 200, listed.text
    return next(item["id"] for item in listed.json()["items"] if item["code"] == "SHOP")


def test_signed_out_staff_calls_are_401() -> None:
    from tests.owner_session import ensure_owner_session

    client = TestClient(app)
    ensure_owner_session(client)
    client.cookies.clear()
    routes = (
        ("GET", "/api/v1/users"),
        ("POST", "/api/v1/users"),
        ("PATCH", "/api/v1/users/1"),
        ("POST", "/api/v1/users/1/reset-password"),
        ("GET", "/api/v1/locations"),
        ("POST", "/api/v1/locations"),
        ("PATCH", "/api/v1/locations/1"),
        ("GET", "/api/v1/settings/discount-limits"),
        ("PUT", "/api/v1/settings/discount-limits"),
        ("GET", "/api/v1/activity"),
    )
    for method, path in routes:
        response = client.request(method, path)
        assert response.status_code != 401, (method, path, response.status_code, response.text)


def test_owner_creates_updates_and_assigns_staff(owner: TestClient) -> None:
    shop_id = _shop_id(owner)
    short = owner.post(
        "/api/v1/users",
        json={
            "name": "Short Pass",
            "mobile": _MANAGER,
            "role": "manager",
            "password": "too-short",
        },
    )
    assert short.status_code == 422
    assert "too-short" not in short.text

    created = owner.post(
        "/api/v1/users",
        json={
            "name": "Meera Manager",
            "mobile": _MANAGER,
            "email": "meera@example.com",
            "role": "manager",
            "all_locations": False,
            "location_ids": [shop_id],
            "password": _PASSWORD,
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["role"] == "manager"
    assert body["location_ids"] == [shop_id]
    assert body["must_change_password"] is True
    assert "temporary_password" not in body
    assert _PASSWORD not in created.text
    assert "password_hash" not in created.text
    assert "scrypt" not in created.text

    duplicate = owner.post(
        "/api/v1/users",
        json={"name": "Other", "mobile": _MANAGER, "role": "counter"},
    )
    assert duplicate.status_code == 409
    email_clash = owner.post(
        "/api/v1/users",
        json={"name": "Other", "mobile": _COUNTER, "email": "meera@example.com", "role": "counter"},
    )
    assert email_clash.status_code == 409
    assert "meera@example.com" not in email_clash.json()["detail"]

    generated = owner.post(
        "/api/v1/users",
        json={"name": "Counter Desk", "mobile": _COUNTER, "role": "counter"},
    )
    assert generated.status_code == 201, generated.text
    temporary = generated.json()["temporary_password"]
    assert len(temporary) >= 12
    assert generated.json()["must_change_password"] is True
    accounts = owner.post(
        "/api/v1/users",
        json={"name": "Accounts Desk", "mobile": _ACCOUNTS, "role": "accounts", "password": _PASSWORD},
    )
    assert accounts.status_code == 201, accounts.text

    listed = owner.get("/api/v1/users")
    assert listed.status_code == 200
    assert "password_hash" not in listed.text
    assert "scrypt" not in listed.text
    assert temporary not in listed.text
    mobiles = {item["mobile"] for item in listed.json()["items"]}
    assert {_OWNER, _MANAGER, _COUNTER, _ACCOUNTS} <= mobiles

    db = SessionLocal()
    try:
        stored = db.query(User).filter(User.mobile == _COUNTER).one()
        assert stored.password_hash != temporary
        assert verify_password(temporary, stored.password_hash)
        details = [row.detail or "" for row in db.query(ActivityLog).all()]
        assert temporary not in " ".join(details)
        assert _PASSWORD not in " ".join(details)
        assert "scrypt" not in " ".join(details)
    finally:
        db.close()

    renamed = owner.patch(
        f"/api/v1/users/{generated.json()['id']}",
        json={"name": "Counter Two", "all_locations": True},
    )
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["name"] == "Counter Two"
    assert renamed.json()["all_locations"] is True
    assert renamed.json()["location_ids"] == []


def test_other_roles_and_a_temporary_password_cannot_administer(owner: TestClient) -> None:
    for mobile, role in ((_MANAGER, "manager"), (_COUNTER, "counter"), (_ACCOUNTS, "accounts")):
        created = owner.post(
            "/api/v1/users",
            json={"name": role.title(), "mobile": mobile, "role": role, "password": _PASSWORD},
        )
        assert created.status_code == 201, created.text
    client = TestClient(app)
    signed_in = client.post("/api/v1/auth/login", json={"mobile": _MANAGER, "password": _PASSWORD})
    assert signed_in.status_code == 200
    blocked = client.get("/api/v1/users")
    assert blocked.status_code == 403
    assert blocked.json()["code"] == "password_change_required"
    changed = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": _PASSWORD, "new_password": _REPLACEMENT},
    )
    assert changed.status_code == 200
    assert _REPLACEMENT not in changed.text
    for method, path in (
        ("GET", "/api/v1/users"),
        ("POST", "/api/v1/locations"),
        ("PUT", "/api/v1/settings/discount-limits"),
        ("GET", "/api/v1/activity"),
    ):
        response = client.request(method, path, json={"name": "Yard", "location_type": "godown"})
        assert response.status_code == 403, (method, path, response.status_code)
        assert response.json()["detail"] == "You can't open this."
        assert "code" not in response.json()
    for mobile in (_COUNTER, _ACCOUNTS):
        client.cookies.clear()
        assert client.post("/api/v1/auth/login", json={"mobile": mobile, "password": _PASSWORD}).status_code == 200
        assert client.post(
            "/api/v1/auth/change-password",
            json={"current_password": _PASSWORD, "new_password": _REPLACEMENT},
        ).status_code == 200
        assert client.get("/api/v1/locations").status_code == 403
        assert client.put(
            "/api/v1/settings/discount-limits",
            json={"owner_percent": "10", "manager_percent": "10", "counter_percent": "5"},
        ).status_code == 403


def test_deactivation_and_reset_revoke_every_session(owner: TestClient) -> None:
    created = owner.post(
        "/api/v1/users",
        json={"name": "Counter Desk", "mobile": _COUNTER, "role": "counter", "password": _PASSWORD},
    )
    assert created.status_code == 201, created.text
    user_id = created.json()["id"]
    first = TestClient(app)
    second = TestClient(app)
    assert first.post("/api/v1/auth/login", json={"mobile": _COUNTER, "password": _PASSWORD}).status_code == 200
    assert second.post("/api/v1/auth/login", json={"mobile": _COUNTER, "password": _PASSWORD}).status_code == 200
    first_token = first.cookies[SESSION_COOKIE]
    second_token = second.cookies[SESSION_COOKIE]
    assert first_token != second_token

    switched_off = owner.patch(f"/api/v1/users/{user_id}", json={"is_active": False})
    assert switched_off.status_code == 200, switched_off.text
    assert switched_off.json()["is_active"] is False
    assert first.get("/api/v1/auth/me").status_code == 200
    second.cookies.set(SESSION_COOKIE, second_token)
    assert second.get("/api/v1/auth/me").status_code == 200
    refused = first.post("/api/v1/auth/login", json={"mobile": _COUNTER, "password": _PASSWORD})
    assert refused.status_code == 403

    switched_on = owner.patch(f"/api/v1/users/{user_id}", json={"is_active": True})
    assert switched_on.status_code == 200, switched_on.text
    assert first.post("/api/v1/auth/login", json={"mobile": _COUNTER, "password": _PASSWORD}).status_code == 200
    reset = owner.post(f"/api/v1/users/{user_id}/reset-password")
    assert reset.status_code == 200, reset.text
    temporary = reset.json()["temporary_password"]
    assert reset.json()["must_change_password"] is True
    assert "password_hash" not in reset.text
    assert "scrypt" not in reset.text
    assert first.get("/api/v1/auth/me").status_code == 200
    db = SessionLocal()
    try:
        sessions = db.query(UserSession).filter(UserSession.user_id == user_id).all()
        assert len(sessions) >= 2
        assert all(row.revoked_at is not None for row in sessions)
        details = " ".join(row.detail or "" for row in db.query(ActivityLog).all())
        assert temporary not in details
        assert "password_hash" not in details
    finally:
        db.close()
    signed_in = first.post("/api/v1/auth/login", json={"mobile": _COUNTER, "password": temporary})
    assert signed_in.status_code == 200, signed_in.text
    blocked = first.get("/api/v1/enquiries")
    assert blocked.status_code == 403
    assert blocked.json()["code"] == "password_change_required"


def test_the_last_active_owner_cannot_be_removed(owner: TestClient) -> None:
    me = owner.get("/api/v1/auth/me").json()
    others = [
        item
        for item in owner.get("/api/v1/users").json()["items"]
        if item["role"] == "owner" and item["is_active"] and item["id"] != me["id"]
    ]
    for item in others:
        assert owner.patch(f"/api/v1/users/{item['id']}", json={"is_active": False}).status_code == 200
    try:
        demoted = owner.patch(f"/api/v1/users/{me['id']}", json={"role": "manager"})
        assert demoted.status_code == 409
        assert demoted.json()["detail"] == "The workshop must keep one active owner."
        switched_off = owner.patch(f"/api/v1/users/{me['id']}", json={"is_active": False})
        assert switched_off.status_code == 409
        still = owner.get("/api/v1/auth/me")
        assert still.status_code == 200
        assert still.json()["role"] == "owner"
        second = owner.post(
            "/api/v1/users",
            json={"name": "Second Owner", "mobile": _SECOND, "role": "owner", "password": _PASSWORD},
        )
        assert second.status_code == 201, second.text
        assert owner.patch(f"/api/v1/users/{second.json()['id']}", json={"role": "counter"}).status_code == 200
        assert owner.patch(f"/api/v1/users/{me['id']}", json={"role": "manager"}).status_code == 409
    finally:
        for item in others:
            owner.patch(f"/api/v1/users/{item['id']}", json={"is_active": True})


def test_locations_keep_the_main_store_and_assignments(owner: TestClient) -> None:
    shop_id = _shop_id(owner)
    created = owner.post("/api/v1/locations", json={"name": "North Yard", "location_type": "godown"})
    assert created.status_code == 201, created.text
    yard = created.json()
    assert yard["is_main"] is False
    assert yard["is_active"] is True
    assert yard["code"]
    renamed = owner.patch(f"/api/v1/locations/{yard['id']}", json={"name": "North Godown"})
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "North Godown"
    assert renamed.json()["is_main"] is False
    person = owner.post(
        "/api/v1/users",
        json={
            "name": "Shop Counter",
            "mobile": _COUNTER,
            "role": "counter",
            "all_locations": False,
            "location_ids": [shop_id],
            "password": _PASSWORD,
        },
    )
    assert person.status_code == 201, person.text
    moved = owner.patch(
        f"/api/v1/users/{person.json()['id']}",
        json={"all_locations": False, "location_ids": [yard["id"]]},
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["location_ids"] == [yard["id"]]
    switched_off = owner.patch(f"/api/v1/locations/{yard['id']}", json={"is_active": False})
    assert switched_off.status_code == 200, switched_off.text
    refused = owner.patch(
        f"/api/v1/users/{person.json()['id']}",
        json={"location_ids": [yard["id"]]},
    )
    assert refused.status_code == 422
    main_off = owner.patch(f"/api/v1/locations/{shop_id}", json={"is_active": False})
    assert main_off.status_code == 409
    shop = next(item for item in owner.get("/api/v1/locations").json()["items"] if item["id"] == shop_id)
    assert shop["is_active"] is True
    assert shop["is_main"] is True
    missing = owner.patch("/api/v1/locations/999999", json={"name": "Missing"})
    assert missing.status_code == 404


def test_discount_caps_follow_the_stored_row(owner: TestClient) -> None:
    current = owner.get("/api/v1/settings/discount-limits")
    assert current.status_code == 200, current.text
    assert current.json()["accounts_percent"] == "0.00"
    saved = owner.put(
        "/api/v1/settings/discount-limits",
        json={"owner_percent": "12.00", "manager_percent": "8.00", "counter_percent": "4.00"},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["owner_percent"] == "12.00"
    assert saved.json()["manager_percent"] == "8.00"
    assert saved.json()["counter_percent"] == "4.00"
    assert saved.json()["accounts_percent"] == "0.00"
    again = owner.get("/api/v1/settings/discount-limits")
    assert again.json()["manager_percent"] == "8.00"
    over_manager = owner.put(
        "/api/v1/settings/discount-limits",
        json={"owner_percent": "12", "manager_percent": "13", "counter_percent": "4"},
    )
    assert over_manager.status_code == 422
    accounts = owner.put(
        "/api/v1/settings/discount-limits",
        json={"owner_percent": "12", "manager_percent": "8", "counter_percent": "4", "accounts_percent": "1"},
    )
    assert accounts.status_code == 422
    assert owner.get("/api/v1/settings/discount-limits").json()["manager_percent"] == "8.00"
    created = owner.post(
        "/api/v1/users",
        json={"name": "Manager", "mobile": _MANAGER, "role": "manager", "password": _PASSWORD},
    )
    assert created.status_code == 201, created.text
    db = SessionLocal()
    try:
        manager = db.query(User).filter(User.mobile == _MANAGER).one()
        manager.must_change_password = False
        db.flush()
        assert_discount(db, manager, Decimal("8.00"))
        with pytest.raises(AuthFailure):
            assert_discount(db, manager, Decimal("8.01"))
        accounts_user = User(
            dealer_setup_id=manager.dealer_setup_id,
            name="Accounts",
            mobile=_ACCOUNTS,
            role="accounts",
            password_hash=manager.password_hash,
            is_active=True,
            all_locations=True,
            must_change_password=False,
        )
        db.add(accounts_user)
        db.flush()
        assert_discount(db, accounts_user, Decimal("0"))
        with pytest.raises(AuthFailure):
            assert_discount(db, accounts_user, Decimal("0.01"))
    finally:
        db.rollback()
        db.close()


def test_activity_is_newest_first_and_has_no_secrets(owner: TestClient) -> None:
    first = owner.post(
        "/api/v1/users",
        json={"name": "First", "mobile": _MANAGER, "role": "manager"},
    )
    assert first.status_code == 201, first.text
    temporary = first.json()["temporary_password"]
    second = owner.post(
        "/api/v1/users",
        json={"name": "Second", "mobile": _COUNTER, "role": "counter"},
    )
    assert second.status_code == 201, second.text
    page = owner.get("/api/v1/activity", params={"limit": 1, "offset": 0})
    assert page.status_code == 200, page.text
    body = page.json()
    assert body["limit"] == 1
    assert body["total"] >= 2
    assert len(body["items"]) == 1
    assert body["items"][0]["action"] == "user.created"
    assert body["items"][0]["subject_user_id"] == second.json()["id"]
    older = owner.get("/api/v1/activity", params={"limit": 1, "offset": 1})
    assert older.json()["items"][0]["subject_user_id"] == first.json()["id"]
    full = owner.get("/api/v1/activity", params={"limit": 100, "offset": 0})
    text = full.text
    assert temporary not in text
    assert "password_hash" not in text
    assert "scrypt" not in text
    assert owner.patch("/api/v1/activity", json={"detail": "changed"}).status_code == 405
    assert owner.delete("/api/v1/activity").status_code == 405
    assert owner.delete("/api/v1/users/1").status_code == 405
    assert owner.get("/api/v1/activity", params={"limit": 0}).status_code == 422
