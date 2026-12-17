from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.auth.permissions import SETUP_WRITE_ROLES, roles_with_action
from app.auth.sessions import SESSION_COOKIE
from app.db.session import get_db
from app.models.access import User, UserSession
from app.services.auth import ensure_module_access, ensure_role_access, load_session


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> tuple[User, UserSession]:
    """Load the user from the session cookie. The client does not supply the role."""
    token = request.cookies.get(SESSION_COOKIE)
    return load_session(db, token)


def require_module(module: str):
    """Session plus the single module map. A temporary password is rejected here."""

    def require_module_dependency(
        current: tuple[User, UserSession] = Depends(get_current_user),
    ) -> User:
        user, _session = current
        ensure_module_access(user, module)
        return user

    require_module_dependency.permission_marker = ("module", module)
    return require_module_dependency


def require_owner(current: tuple[User, UserSession] = Depends(get_current_user)) -> User:
    """Owner-only route. Setup writes use this."""
    user, _session = current
    ensure_role_access(user, SETUP_WRITE_ROLES)
    return user


require_owner.permission_marker = ("roles", *SETUP_WRITE_ROLES)


def require_action(action: str):
    """Session plus the roles that hold this action in the single permission map."""

    allowed = roles_with_action(action)

    def require_action_dependency(
        current: tuple[User, UserSession] = Depends(get_current_user),
    ) -> User:
        user, _session = current
        ensure_role_access(user, allowed)
        return user

    require_action_dependency.permission_marker = ("roles", *allowed)
    return require_action_dependency


def require_roles(*roles: str):
    """Session plus an explicit role list from the approved route table."""

    allowed = tuple(roles)

    def require_roles_dependency(
        current: tuple[User, UserSession] = Depends(get_current_user),
    ) -> User:
        user, _session = current
        ensure_role_access(user, allowed)
        return user

    require_roles_dependency.permission_marker = ("roles", *allowed)
    return require_roles_dependency
