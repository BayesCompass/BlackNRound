import asyncio
import hashlib
import time
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.auth.errors import AuthFailure
from app.auth.passwords import hash_password, verify_password
from app.auth.pending import PUBLIC_ROUTES, SESSION_ROUTES, assert_route_inventory, observed_permission
from app.auth.sessions import SESSION_COOKIE, SESSION_SECONDS
from app.core.config import settings
from app.db.session import SessionLocal, engine
from app.main import app
from app.models.access import ActivityLog, DiscountLimits, User, UserSession
from app.services.auth import _acquire_login_lock, _mobile_lock_key, ensure_module_access

_PASSWORD = "owner-password-1"
_MOBILE = "9000000011"
_OTHER = "9000000012"
_ALLOWED_ORIGIN = "http://127.0.0.1:4178"


def _reset() -> None:
    db = SessionLocal()
    try:
        db.execute(text("ALTER TABLE users DISABLE TRIGGER USER"))
        db.execute(text("DELETE FROM activity_log"))
        db.execute(text("DELETE FROM user_sessions"))
        db.execute(text("DELETE FROM user_locations"))
        db.execute(text("DELETE FROM discount_limits"))
        db.execute(text("DELETE FROM users"))
        db.commit()
    finally:
        db.execute(text("ALTER TABLE users ENABLE TRIGGER USER"))
        db.commit()
        db.close()


@pytest.fixture(autouse=True)
def clean_access_tables():
    """Remove sign-in rows so later setup tests can still replace the workshop row."""
    _reset()
    yield
    _reset()


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


def _bootstrap(client: TestClient, mobile: str = _MOBILE, password: str = _PASSWORD) -> httpx.Response:
    return client.post(
        "/api/v1/auth/bootstrap",
        json={"name": "Workshop owner", "mobile": mobile, "password": password},
    )


def _login(client: TestClient, mobile: str = _MOBILE, password: str = _PASSWORD) -> httpx.Response:
    return client.post("/api/v1/auth/login", json={"mobile": mobile, "password": password})


def _cookie(response: httpx.Response) -> str:
    return response.cookies[SESSION_COOKIE]


def test_password_hash_uses_a_fresh_salt() -> None:
    first = hash_password(_PASSWORD)
    second = hash_password(_PASSWORD)
    assert first != _PASSWORD
    assert first != second
    assert first.startswith("scrypt$")
    assert verify_password(_PASSWORD, first) is True
    assert verify_password("wrong-password-1", first) is False
    assert verify_password(_PASSWORD, None) is False


def test_bootstrap_status_is_public_and_closes_after_first_owner(client: TestClient) -> None:
    open_status = client.get("/api/v1/auth/bootstrap-status")
    assert open_status.status_code == 200
    assert open_status.json() == {"available": True}
    assert _bootstrap(client).status_code == 201
    closed = client.get("/api/v1/auth/bootstrap-status")
    assert closed.status_code == 200
    assert closed.json() == {"available": False}
    assert closed.json().keys() == {"available"}
    assert "password" not in closed.text
    assert "mobile" not in closed.text


def test_bootstrap_creates_one_owner_and_default_discount_row(client: TestClient) -> None:
    created = _bootstrap(client)
    assert created.status_code == 201
    body = created.json()
    assert body["role"] == "owner"
    assert body["must_change_password"] is False
    assert body["discount_cap"] == "15.00"
    assert "dashboard" in body["modules"]
    assert _PASSWORD not in created.text
    assert "scrypt$" not in created.text
    assert "password_hash" not in body
    again = _bootstrap(client, mobile="9000000099", password="another-password")
    assert again.status_code == 409
    assert again.json()["detail"] == "Bootstrap has already been completed."
    db = SessionLocal()
    try:
        owners = db.query(User).all()
        assert len(owners) == 1
        assert owners[0].role == "owner"
        assert owners[0].is_active is True
        assert owners[0].password_hash != _PASSWORD
        assert verify_password(_PASSWORD, owners[0].password_hash) is True
        limits = db.query(DiscountLimits).one()
        assert (limits.owner_percent, limits.manager_percent, limits.counter_percent, limits.accounts_percent) == (
            15,
            10,
            5,
            0,
        )
        activity = db.query(ActivityLog).one()
        assert activity.action == "user.created"
        assert _PASSWORD not in (activity.detail or "")
        assert "scrypt$" not in (activity.detail or "")
    finally:
        db.close()


def test_short_password_is_rejected_without_echoing_it(client: TestClient) -> None:
    secret = "short-pass"
    response = client.post(
        "/api/v1/auth/bootstrap",
        json={"name": "Workshop owner", "mobile": _MOBILE, "password": secret},
    )
    assert response.status_code == 422
    assert secret not in response.text
    assert "Use at least 12 characters." in response.text


def test_concurrent_bootstrap_keeps_one_owner_and_one_discount_row() -> None:
    _reset()

    async def both() -> list[httpx.Response]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as first, httpx.AsyncClient(
            transport=transport, base_url="http://test"
        ) as second:
            return list(
                await asyncio.gather(
                    first.post(
                        "/api/v1/auth/bootstrap",
                        json={"name": "First racer", "mobile": "9000000021", "password": _PASSWORD},
                    ),
                    second.post(
                        "/api/v1/auth/bootstrap",
                        json={"name": "Second racer", "mobile": "9000000022", "password": "other-password-1"},
                    ),
                )
            )

    responses = asyncio.run(both())
    codes = sorted(response.status_code for response in responses)
    assert codes == [201, 409]
    db = SessionLocal()
    try:
        assert db.query(User).count() == 1
        assert db.query(DiscountLimits).count() == 1
        assert db.query(ActivityLog).filter(ActivityLog.action == "user.created").count() == 1
    finally:
        db.close()


def test_login_cookie_session_and_me_hide_secrets(client: TestClient) -> None:
    assert _bootstrap(client).status_code == 201
    wrong = _login(client, password="wrong-password-1")
    unknown = _login(client, mobile="9000000088", password="wrong-password-1")
    assert wrong.status_code == 401
    assert unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert _PASSWORD not in wrong.text
    signed_in = _login(client)
    assert signed_in.status_code == 200
    header = signed_in.headers["set-cookie"]
    assert "HttpOnly" in header
    assert "SameSite=lax" in header
    assert "Path=/" in header
    assert f"Max-Age={SESSION_SECONDS}" in header
    assert "Secure" not in header
    token = _cookie(signed_in)
    assert token not in signed_in.text
    db = SessionLocal()
    try:
        stored = db.query(UserSession).one()
        assert stored.token_hash == hashlib.sha256(token.encode("utf-8")).hexdigest()
        assert stored.token_hash != token
        assert stored.revoked_at is None
    finally:
        db.close()
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    body = me.json()
    assert body["role"] == "owner"
    assert body["modules"][0] == "dashboard"
    assert "password_hash" not in body
    assert _PASSWORD not in me.text
    assert token not in me.text


def test_inactive_user_is_rejected(client: TestClient) -> None:
    assert _bootstrap(client).status_code == 201
    db = SessionLocal()
    try:
        db.add(
            User(
                dealer_setup_id=db.query(User).one().dealer_setup_id,
                name="Counter desk",
                mobile=_OTHER,
                role="counter",
                password_hash=hash_password("inactive-pass-1"),
                is_active=False,
                all_locations=True,
            )
        )
        db.commit()
    finally:
        db.close()
    rejected = _login(client, mobile=_OTHER, password="inactive-pass-1")
    assert rejected.status_code == 403
    assert rejected.json()["detail"] == "This account is switched off."
    assert "inactive-pass-1" not in rejected.text


def test_five_failures_in_fifteen_minutes_return_429(client: TestClient) -> None:
    assert _bootstrap(client).status_code == 201
    for _ in range(5):
        assert _login(client, password="wrong-password-1").status_code == 401
    blocked = _login(client)
    assert blocked.status_code == 429
    db = SessionLocal()
    try:
        failures = db.query(ActivityLog).filter(ActivityLog.action == "auth.login_failed").all()
        assert len(failures) == 5
        for row in failures:
            assert _PASSWORD not in (row.detail or "")
            row.created_at = datetime.now(UTC) - timedelta(minutes=16)
        db.commit()
    finally:
        db.close()
    assert _login(client).status_code == 200


def test_login_lock_key_is_stable_and_per_mobile() -> None:
    assert _mobile_lock_key("9000000031") == _mobile_lock_key("9000000031")
    assert _mobile_lock_key("9000000031") != _mobile_lock_key("9000000032")
    assert _mobile_lock_key("90000 00031") == _mobile_lock_key("9000000031")
    assert -2**63 <= _mobile_lock_key("9000000031") < 2**63


def test_non_postgresql_login_lock_is_refused() -> None:
    class _Dialect:
        name = "sqlite"

    class _Bind:
        dialect = _Dialect()

    class _Session:
        def get_bind(self) -> _Bind:
            return _Bind()

    with pytest.raises(AuthFailure) as refused:
        _acquire_login_lock(_Session(), "9000000031")  # type: ignore[arg-type]
    assert refused.value.status_code == 503


def test_concurrent_failures_for_one_mobile_stop_at_five() -> None:
    mobile = "9000000041"

    async def burst() -> list[int]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            responses = await asyncio.gather(
                *[
                    client.post("/api/v1/auth/login", json={"mobile": mobile, "password": "wrong-password-1"})
                    for _ in range(8)
                ]
            )
        return [response.status_code for response in responses]

    codes = asyncio.run(burst())
    assert codes.count(401) == 5
    assert codes.count(429) == 3
    db = SessionLocal()
    try:
        failures = db.query(ActivityLog).filter(ActivityLog.action == "auth.login_failed").all()
        assert len(failures) == 5
        assert {row.detail for row in failures} == {f"{mobile} unknown"}
        assert _PASSWORD not in "".join(row.detail or "" for row in failures)
    finally:
        db.close()


def test_different_mobiles_do_not_share_the_login_lock() -> None:
    key_a = _mobile_lock_key("9000000051")
    key_b = _mobile_lock_key("9000000052")
    first = engine.connect()
    second = engine.connect()
    first_txn = first.begin()
    second_txn = second.begin()
    try:
        first.execute(text("SELECT pg_advisory_xact_lock(CAST(:key AS bigint))"), {"key": key_a})
        second.execute(text("SET LOCAL lock_timeout = '750ms'"))
        started = time.monotonic()
        second.execute(text("SELECT pg_advisory_xact_lock(CAST(:key AS bigint))"), {"key": key_b})
        assert time.monotonic() - started < 0.5
        with pytest.raises(OperationalError):
            second.execute(text("SELECT pg_advisory_xact_lock(CAST(:key AS bigint))"), {"key": key_a})
    finally:
        second_txn.rollback()
        second.close()
        first_txn.rollback()
        first.close()


def test_successful_login_does_not_add_a_failure(client: TestClient) -> None:
    assert _bootstrap(client).status_code == 201
    assert _login(client, password="wrong-password-1").status_code == 401
    assert _login(client).status_code == 200
    db = SessionLocal()
    try:
        failures = db.query(ActivityLog).filter(ActivityLog.action == "auth.login_failed").count()
        successes = db.query(ActivityLog).filter(ActivityLog.action == "auth.login").count()
        assert failures == 1
        assert successes == 1
    finally:
        db.close()


def test_expired_and_revoked_sessions_are_rejected(client: TestClient) -> None:
    assert _bootstrap(client).status_code == 201
    signed_in = _login(client)
    token = _cookie(signed_in)
    db = SessionLocal()
    try:
        db.query(UserSession).update({UserSession.expires_at: datetime.now(UTC) - timedelta(minutes=1)})
        db.commit()
    finally:
        db.close()
    expired = client.get("/api/v1/auth/me")
    assert expired.status_code == 401
    assert "Sign in required." in expired.text
    db = SessionLocal()
    try:
        db.query(UserSession).update(
            {UserSession.expires_at: datetime.now(UTC) + timedelta(hours=12), UserSession.revoked_at: datetime.now(UTC)}
        )
        db.commit()
    finally:
        db.close()
    client.cookies.set(SESSION_COOKIE, token)
    revoked = client.get("/api/v1/auth/me")
    assert revoked.status_code == 401


def test_deactivated_user_session_is_revoked(client: TestClient) -> None:
    assert _bootstrap(client).status_code == 201
    db = SessionLocal()
    try:
        owner = db.query(User).one()
        db.add(
            User(
                dealer_setup_id=owner.dealer_setup_id,
                name="Counter desk",
                mobile=_OTHER,
                role="counter",
                password_hash=hash_password("counter-password"),
                is_active=True,
                all_locations=True,
            )
        )
        db.commit()
    finally:
        db.close()
    signed_in = _login(client, mobile=_OTHER, password="counter-password")
    assert signed_in.status_code == 200
    db = SessionLocal()
    try:
        counter = db.query(User).filter(User.mobile == _OTHER).one()
        counter.is_active = False
        db.commit()
    finally:
        db.close()
    rejected = client.get("/api/v1/auth/me")
    assert rejected.status_code == 401
    db = SessionLocal()
    try:
        session = db.query(UserSession).join(User).filter(User.mobile == _OTHER).one()
        assert session.revoked_at is not None
    finally:
        db.close()


def test_logout_revokes_the_token(client: TestClient) -> None:
    assert _bootstrap(client).status_code == 201
    assert _login(client).status_code == 200
    signed_out = client.post("/api/v1/auth/logout")
    assert signed_out.status_code == 200
    assert "Max-Age=0" in signed_out.headers["set-cookie"] or "max-age=0" in signed_out.headers["set-cookie"].lower()
    reused = client.get("/api/v1/auth/me")
    assert reused.status_code == 401
    db = SessionLocal()
    try:
        session = db.query(UserSession).one()
        assert session.revoked_at is not None
        logout_row = db.query(ActivityLog).filter(ActivityLog.action == "auth.logout").one()
        assert _PASSWORD not in (logout_row.detail or "")
    finally:
        db.close()


def test_password_change_revokes_other_sessions_and_clears_the_temporary_flag(client: TestClient) -> None:
    assert _bootstrap(client).status_code == 201
    first = _login(client)
    first_token = _cookie(first)
    second = _login(client)
    second_token = _cookie(second)
    assert first_token != second_token
    client.cookies.set(SESSION_COOKIE, first_token)
    rejected = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "wrong-password-1", "new_password": "replacement-pass"},
    )
    assert rejected.status_code == 401
    changed = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": _PASSWORD, "new_password": "replacement-pass"},
    )
    assert changed.status_code == 200
    assert "replacement-pass" not in changed.text
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    client.cookies.set(SESSION_COOKIE, second_token)
    assert client.get("/api/v1/auth/me").status_code == 401
    client.cookies.set(SESSION_COOKIE, first_token)
    assert client.get("/api/v1/auth/me").status_code == 200
    db = SessionLocal()
    try:
        owner = db.query(User).one()
        assert owner.must_change_password is False
        assert verify_password("replacement-pass", owner.password_hash) is True
        assert _PASSWORD not in db.query(ActivityLog).filter(ActivityLog.action == "user.password_reset").one().detail
    finally:
        db.close()


def test_temporary_password_hides_modules_until_it_is_changed(client: TestClient) -> None:
    assert _bootstrap(client).status_code == 201
    db = SessionLocal()
    try:
        owner = db.query(User).one()
        owner.must_change_password = True
        db.commit()
        owner_id = owner.id
    finally:
        db.close()
    assert _login(client).status_code == 200
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["must_change_password"] is True
    assert me.json()["modules"] == []
    assert me.json()["actions"] == []
    db = SessionLocal()
    try:
        owner = db.get(User, owner_id)
        assert owner is not None
        with pytest.raises(AuthFailure) as blocked:
            ensure_module_access(owner, "crm")
        assert blocked.value.status_code == 403
        assert blocked.value.code == "password_change_required"
    finally:
        db.close()
    changed = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": _PASSWORD, "new_password": "replacement-pass"},
    )
    assert changed.status_code == 200
    opened = client.get("/api/v1/auth/me")
    assert opened.json()["must_change_password"] is False
    assert "crm" in opened.json()["modules"]
    db = SessionLocal()
    try:
        owner = db.get(User, owner_id)
        assert owner is not None
        ensure_module_access(owner, "crm")
    finally:
        db.close()


def test_authenticated_writes_require_an_allowed_origin(client: TestClient) -> None:
    assert _bootstrap(client).status_code == 201
    assert _login(client).status_code == 200
    missing = client.post("/api/v1/auth/logout", headers={"Sec-Fetch-Site": "same-origin"})
    assert missing.status_code == 403
    assert missing.json()["detail"] == "This origin is not allowed."
    assert client.get("/api/v1/auth/me").status_code == 200
    invalid = client.post(
        "/api/v1/auth/logout",
        headers={"Origin": "https://evil.example", "Host": "127.0.0.1:4178"},
    )
    assert invalid.status_code == 403
    assert "evil.example" not in invalid.text
    assert client.get("/api/v1/auth/me").status_code == 200
    cross_site = client.post("/api/v1/auth/login", headers={"Sec-Fetch-Site": "cross-site"}, json={"mobile": _MOBILE, "password": _PASSWORD})
    assert cross_site.status_code == 403
    assert cross_site.json()["detail"] == "Cross-site requests are not allowed."
    allowed = client.post(
        "/api/v1/auth/logout",
        headers={"Origin": _ALLOWED_ORIGIN, "Sec-Fetch-Site": "same-origin"},
    )
    assert allowed.status_code == 200
    assert settings.allowed_auth_origins == {"http://127.0.0.1:4178", "http://localhost:4178"}


def test_every_api_route_is_classified(client: TestClient) -> None:
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/setup").status_code == 401
    assert client.get("/api/v1/enquiries").status_code == 401
    assert client.post("/api/v1/simulation/forecast").status_code == 401
    observed: dict[tuple[str, str], tuple[str, ...]] = {}
    for path, route in _api_routes():
        marker = observed_permission(route.dependant)
        for method in route.methods:
            if method in {"HEAD", "OPTIONS"}:
                continue
            observed[(method, path)] = marker
            if (method, path) in PUBLIC_ROUTES:
                assert marker == ("public",)
            elif (method, path) in SESSION_ROUTES:
                assert marker == ("session",)
                assert "get_current_user" in _dependency_names(route.dependant)
    assert_route_inventory(observed)
    stale = dict(observed)
    stale[("GET", "/api/v1/not-classified")] = ("public",)
    with pytest.raises(AssertionError, match="unclassified"):
        assert_route_inventory(stale)
    mismatched = dict(observed)
    mismatched[("GET", "/api/v1/setup")] = ("module", "settings")
    with pytest.raises(AssertionError, match="permission mismatch"):
        assert_route_inventory(mismatched)


def _api_routes():
    def walk(route: object, prefix: str):
        if isinstance(route, APIRoute):
            yield prefix + route.path, route
            return
        if type(route).__name__ != "_IncludedRouter":
            return
        extra = getattr(getattr(route, "include_context", None), "prefix", "") or ""
        for child in route.original_router.routes:
            yield from walk(child, prefix + extra)

    for route in app.routes:
        yield from walk(route, "")


def _dependency_names(dependant: object) -> set[str]:
    names: set[str] = set()
    for child in getattr(dependant, "dependencies", []):
        call = getattr(child, "call", None)
        if call is not None:
            names.add(call.__name__)
        names.update(_dependency_names(child))
    return names


def test_secure_cookie_follows_the_environment_flag(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    assert _bootstrap(client).status_code == 201
    monkeypatch.setattr(settings, "cookie_secure", True)
    signed_in = _login(client)
    assert "Secure" in signed_in.headers["set-cookie"]
