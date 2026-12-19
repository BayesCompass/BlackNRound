import hashlib
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.errors import AuthFailure
from app.auth.passwords import hash_password, verify_password
from app.auth.permissions import DEFAULT_DISCOUNTS, access_payload
from app.auth.sessions import hash_session_token, new_session_token, session_expiry, token_matches
from app.models.access import ActivityLog, DiscountLimits, Location, User, UserLocation, UserSession
from app.models.settings import BusinessProfile

_INVALID_LOGIN = "The mobile number or password is not right."
_BOOTSTRAP_DONE = "Bootstrap has already been completed."
_WORKSHOP_MISSING = "The workshop is not set up yet."
_FAILURE_LIMIT = 5
_FAILURE_WINDOW = timedelta(minutes=15)


def _workshop_id(db: Session, *, lock: bool) -> int:
    statement = "SELECT id FROM dealer_setups WHERE singleton_key IS TRUE"
    if lock:
        statement += " FOR UPDATE"
    workshop_id = db.execute(text(statement)).scalar_one_or_none()
    if workshop_id is None:
        raise AuthFailure(409, _WORKSHOP_MISSING)
    return int(workshop_id)


def _record(db: Session, workshop_id: int, action: str, detail: str, *, actor_id: int | None, subject_id: int | None) -> None:
    db.add(
        ActivityLog(
            dealer_setup_id=workshop_id,
            actor_user_id=actor_id,
            subject_user_id=subject_id,
            action=action,
            detail=detail,
        )
    )


def _normalized_login_mobile(mobile: str) -> str:
    """The 10-digit sign-in number, without spaces. Empty when it is not that shape."""
    digits = "".join(character for character in mobile if character.isdigit())
    if len(digits) == 10 and digits[0] in "6789":
        return digits
    return ""


def _mobile_lock_key(mobile: str) -> int:
    """Stable signed 64-bit key. Python hash() changes between processes."""
    normalized = _normalized_login_mobile(mobile) or mobile
    digest = hashlib.sha256(f"bnr-login:{normalized}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big", signed=True)


def _acquire_login_lock(db: Session, mobile: str) -> None:
    """Serialize sign-in attempts for one mobile until this transaction ends."""
    if db.get_bind().dialect.name != "postgresql":
        raise AuthFailure(503, "Sign-in is unavailable.")
    db.execute(
        text("SELECT pg_advisory_xact_lock(CAST(:key AS bigint))"),
        {"key": _mobile_lock_key(mobile)},
    )


def _failure_count(db: Session, mobile: str, now: datetime) -> int:
    cutoff = now - _FAILURE_WINDOW
    return (
        db.query(ActivityLog)
        .filter(
            ActivityLog.action == "auth.login_failed",
            ActivityLog.created_at >= cutoff,
            ActivityLog.detail.startswith(f"{mobile} "),
        )
        .count()
    )


def _location_ids(db: Session, user: User) -> list[int]:
    if user.all_locations:
        rows = (
            db.query(Location.id)
            .filter(Location.dealer_setup_id == user.dealer_setup_id, Location.is_active.is_(True))
            .order_by(Location.id)
            .all()
        )
        return [row[0] for row in rows]
    rows = (
        db.query(UserLocation.location_id)
        .filter(UserLocation.user_id == user.id)
        .order_by(UserLocation.location_id)
        .all()
    )
    return [row[0] for row in rows]


def _discount_cap(db: Session, user: User) -> Decimal:
    limits = db.query(DiscountLimits).filter(DiscountLimits.dealer_setup_id == user.dealer_setup_id).one_or_none()
    column = f"{user.role}_percent"
    if limits is None:
        return DEFAULT_DISCOUNTS[column]
    return getattr(limits, column)


def profile(db: Session, user: User) -> dict[str, object]:
    access = access_payload(user.role, must_change_password=user.must_change_password)
    workshop = (
        db.query(BusinessProfile)
        .filter(BusinessProfile.dealer_setup_id == user.dealer_setup_id)
        .one_or_none()
    )
    return {
        "id": user.id,
        "name": user.name,
        "mobile": user.mobile,
        "role": user.role,
        "all_locations": user.all_locations,
        "location_ids": _location_ids(db, user),
        "discount_cap": _discount_cap(db, user),
        "must_change_password": user.must_change_password,
        "modules": access["modules"],
        "actions": access["actions"],
        "capabilities": access["capabilities"],
        "trade_name": workshop.trade_name if workshop is not None else "",
        "short_code": workshop.short_code if workshop is not None else "",
        "logo": workshop.logo if workshop is not None else None,
    }


def bootstrap_available(db: Session) -> dict[str, bool]:
    """Public flag only: whether the first-owner form may still be shown."""
    existing = db.execute(text("SELECT count(*) FROM users")).scalar_one()
    return {"available": int(existing) == 0}


def bootstrap_owner(db: Session, *, name: str, mobile: str, password: str) -> dict[str, object]:
    """Create the first owner, the discount row, and the activity row under one workshop lock."""
    workshop_id = _workshop_id(db, lock=True)
    existing = db.execute(text("SELECT count(*) FROM users")).scalar_one()
    if int(existing) != 0:
        raise AuthFailure(409, _BOOTSTRAP_DONE)
    owner = User(
        dealer_setup_id=workshop_id,
        name=name,
        mobile=mobile,
        role="owner",
        password_hash=hash_password(password),
        must_change_password=False,
        all_locations=True,
        is_active=True,
    )
    db.add(owner)
    db.add(
        DiscountLimits(
            dealer_setup_id=workshop_id,
            owner_percent=DEFAULT_DISCOUNTS["owner_percent"],
            manager_percent=DEFAULT_DISCOUNTS["manager_percent"],
            counter_percent=DEFAULT_DISCOUNTS["counter_percent"],
            accounts_percent=DEFAULT_DISCOUNTS["accounts_percent"],
        )
    )
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AuthFailure(409, _BOOTSTRAP_DONE) from exc
    _record(
        db,
        workshop_id,
        "user.created",
        "First owner created",
        actor_id=owner.id,
        subject_id=owner.id,
    )
    return profile(db, owner)


def login(db: Session, *, mobile: str, password: str, user_agent: str | None) -> str:
    # The lock is transaction-scoped, so commit and rollback both release it.
    # The count is taken only after the lock, including attempts that waited.
    _acquire_login_lock(db, mobile)
    now = datetime.now(UTC)
    workshop_id = _workshop_id(db, lock=False)
    if _failure_count(db, mobile, now) >= _FAILURE_LIMIT:
        raise AuthFailure(429, "Too many sign-in attempts. Wait 15 minutes and try again.")
    user = db.query(User).filter(User.mobile == mobile).one_or_none()
    if user is None:
        verify_password(password, None)
        _record(db, workshop_id, "auth.login_failed", f"{mobile} unknown", actor_id=None, subject_id=None)
        db.commit()
        raise AuthFailure(401, _INVALID_LOGIN)
    if not user.is_active:
        verify_password(password, user.password_hash)
        _record(db, workshop_id, "auth.login_failed", f"{mobile} inactive", actor_id=None, subject_id=user.id)
        db.commit()
        raise AuthFailure(403, "This account is switched off.")
    if not verify_password(password, user.password_hash):
        _record(db, workshop_id, "auth.login_failed", f"{mobile} bad_password", actor_id=None, subject_id=user.id)
        db.commit()
        raise AuthFailure(401, _INVALID_LOGIN)
    token = new_session_token()
    agent = user_agent[:300] if user_agent else None
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=hash_session_token(token),
            expires_at=session_expiry(now),
            user_agent=agent,
        )
    )
    _record(db, workshop_id, "auth.login", mobile, actor_id=user.id, subject_id=user.id)
    return token


def open_access_user(db: Session) -> User:
    """The active owner used when the workshop is opened without a sign-in session."""
    user = (
        db.query(User)
        .filter(User.role == "owner", User.is_active.is_(True))
        .order_by(User.id.asc())
        .first()
    )
    if user is None:
        raise AuthFailure(409, "The workshop is not set up yet.")
    return user


def load_session(db: Session, token: str | None) -> tuple[User, UserSession]:
    if not token:
        raise AuthFailure(401, "Sign in required.", clear_cookie=True)
    digest = hash_session_token(token)
    row = db.query(UserSession).filter(UserSession.token_hash == digest).one_or_none()
    if row is None or not token_matches(row.token_hash, token):
        raise AuthFailure(401, "Sign in required.", clear_cookie=True)
    now = datetime.now(UTC)
    if row.revoked_at is not None or row.expires_at <= now:
        raise AuthFailure(401, "Sign in required.", clear_cookie=True)
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        if row.revoked_at is None:
            row.revoked_at = now
            db.commit()
        raise AuthFailure(401, "Sign in required.", clear_cookie=True)
    return user, row


def logout(db: Session, user: User, session: UserSession) -> None:
    session.revoked_at = datetime.now(UTC)
    _record(
        db,
        user.dealer_setup_id,
        "auth.logout",
        user.mobile,
        actor_id=user.id,
        subject_id=user.id,
    )


def change_password(db: Session, user: User, session: UserSession, *, current_password: str, new_password: str) -> None:
    if not verify_password(current_password, user.password_hash):
        raise AuthFailure(401, "The current password is not right.")
    if verify_password(new_password, user.password_hash):
        raise AuthFailure(422, "Choose a different password.")
    now = datetime.now(UTC)
    user.password_hash = hash_password(new_password)
    user.password_set_at = now
    user.must_change_password = False
    user.updated_at = now
    (
        db.query(UserSession)
        .filter(
            UserSession.user_id == user.id,
            UserSession.id != session.id,
            UserSession.revoked_at.is_(None),
        )
        .update({UserSession.revoked_at: now}, synchronize_session=False)
    )
    _record(
        db,
        user.dealer_setup_id,
        "user.password_reset",
        "Password changed",
        actor_id=user.id,
        subject_id=user.id,
    )


def reject_temporary_password(user: User) -> None:
    if user.must_change_password:
        raise AuthFailure(
            403,
            "Change the temporary password before opening a module.",
            code="password_change_required",
        )


def ensure_module_access(user: User, module: str) -> None:
    """Reject a temporary password, then a role whose module list does not include this one."""
    reject_temporary_password(user)
    allowed = access_payload(user.role, must_change_password=False)["modules"]
    if module not in allowed:
        raise AuthFailure(403, "You can't open this.")


def ensure_role_access(user: User, roles: tuple[str, ...]) -> None:
    """Reject a temporary password, then a role that is not in the route's approved list."""
    reject_temporary_password(user)
    if user.role not in roles:
        raise AuthFailure(403, "You can't open this.")
