import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import Response

from app.core.config import settings

SESSION_COOKIE = "bnr_session"
SESSION_HOURS = 12
SESSION_SECONDS = SESSION_HOURS * 60 * 60


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def token_matches(stored_hash: str, token: str) -> bool:
    return hmac.compare_digest(stored_hash, hash_session_token(token))


def session_expiry(now: datetime | None = None) -> datetime:
    moment = now or datetime.now(UTC)
    return moment + timedelta(hours=SESSION_HOURS)


def apply_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=SESSION_SECONDS,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )
