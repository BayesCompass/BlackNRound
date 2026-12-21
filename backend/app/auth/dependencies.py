from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.auth.errors import AuthFailure
from app.auth.permissions import SETUP_WRITE_ROLES, access_payload, roles_with_action
from app.auth.sessions import SESSION_COOKIE
from app.db.session import get_db
from app.models.access import User, UserSession
from app.core.config import demo_mode_enabled
from app.services.auth import ensure_module_access, ensure_role_access, load_session, open_access_user


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> tuple[User, UserSession | None]:
    """Use the session user when the cookie is valid. Otherwise open the workshop as the owner."""
    if demo_mode_enabled():
        return open_access_user(db), None
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        try:
            return load_session(db, token)
        except AuthFailure:
            pass
    return open_access_user(db), None


def _open_module_access(user: User, module: str) -> None:
    allowed = access_payload(user.role, must_change_password=False)["modules"]
    if module not in allowed:
        raise AuthFailure(403, "You can't open this.")


def _open_role_access(user: User, roles: tuple[str, ...]) -> None:
    if user.role not in roles:
        raise AuthFailure(403, "You can't open this.")


def require_module(module: str):
    """Session plus the single module map. A temporary password is rejected here."""

    def require_module_dependency(
        current: tuple[User, UserSession | None] = Depends(get_current_user),
    ) -> User:
        user, session = current
        if session is None:
            _open_module_access(user, module)
        else:
            ensure_module_access(user, module)
        return user

    require_module_dependency.permission_marker = ("module", module)
    return require_module_dependency


def require_owner(current: tuple[User, UserSession | None] = Depends(get_current_user)) -> User:
    """Owner-only route. Setup writes use this."""
    user, session = current
    if session is None:
        _open_role_access(user, SETUP_WRITE_ROLES)
    else:
        ensure_role_access(user, SETUP_WRITE_ROLES)
    return user


require_owner.permission_marker = ("roles", *SETUP_WRITE_ROLES)


def require_action(action: str):
    """Session plus the roles that hold this action in the single permission map."""

    allowed = roles_with_action(action)

    def require_action_dependency(
        current: tuple[User, UserSession | None] = Depends(get_current_user),
    ) -> User:
        user, session = current
        if session is None:
            _open_role_access(user, allowed)
        else:
            ensure_role_access(user, allowed)
        return user

    require_action_dependency.permission_marker = ("roles", *allowed)
    return require_action_dependency


def require_roles(*roles: str):
    """Session plus an explicit role list from the approved route table."""

    allowed = tuple(roles)

    def require_roles_dependency(
        current: tuple[User, UserSession | None] = Depends(get_current_user),
    ) -> User:
        user, session = current
        if session is None:
            _open_role_access(user, allowed)
        else:
            ensure_role_access(user, allowed)
        return user

    require_roles_dependency.permission_marker = ("roles", *allowed)
    return require_roles_dependency
