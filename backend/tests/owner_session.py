"""Sign the shared test client in as an owner so existing API tests keep their assertions.

The password hash is computed once. Later tests reuse the cookie when it still belongs
to that owner.
"""

from fastapi.testclient import TestClient
from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password
from app.db.session import SessionLocal
from app.models.access import ActivityLog, User, UserLocation, UserSession
from app.models.setup import DealerSetup

OWNER_MOBILE = "9000000091"
OWNER_PASSWORD = "owner-password-1"
_OWNER_HASH: str | None = None


def release_workshop_people(db: Session) -> None:
    """Remove people so a test can replace the workshop row. The last-owner trigger is paused."""
    db.execute(text("ALTER TABLE users DISABLE TRIGGER USER"))
    db.execute(delete(ActivityLog))
    db.execute(delete(UserSession))
    db.execute(delete(UserLocation))
    db.execute(delete(User))
    db.execute(text("ALTER TABLE users ENABLE TRIGGER USER"))


def ensure_owner_session(client: TestClient) -> None:
    global _OWNER_HASH
    db = SessionLocal()
    try:
        dealer_id = db.scalar(select(DealerSetup.id))
        if dealer_id is None:
            raise RuntimeError("The test workshop row is missing.")
        user = db.scalar(select(User).where(User.mobile == OWNER_MOBILE))
        needs_login = False
        if (
            user is None
            or user.dealer_setup_id != dealer_id
            or user.role != "owner"
            or not user.is_active
            or user.must_change_password
        ):
            if _OWNER_HASH is None:
                _OWNER_HASH = hash_password(OWNER_PASSWORD)
            if user is None:
                user = User(
                    dealer_setup_id=dealer_id,
                    name="Test Owner",
                    mobile=OWNER_MOBILE,
                    role="owner",
                    password_hash=_OWNER_HASH,
                    is_active=True,
                    all_locations=True,
                    must_change_password=False,
                )
                db.add(user)
            else:
                user.dealer_setup_id = dealer_id
                user.role = "owner"
                user.is_active = True
                user.must_change_password = False
                user.deactivated_at = None
                user.all_locations = True
                user.password_hash = _OWNER_HASH
            db.commit()
            needs_login = True
            client.cookies.clear()
        owner_id = user.id
    finally:
        db.close()
    if not needs_login:
        me = client.get("/api/v1/auth/me")
        if (
            me.status_code == 200
            and me.json()["id"] == owner_id
            and me.json()["role"] == "owner"
            and me.json()["must_change_password"] is False
        ):
            return
    signed_in = client.post(
        "/api/v1/auth/login",
        json={"mobile": OWNER_MOBILE, "password": OWNER_PASSWORD},
    )
    assert signed_in.status_code == 200, signed_in.text
