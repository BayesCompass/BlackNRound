from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.sessions import apply_session_cookie, clear_session_cookie
from app.db.session import get_db
from app.models.access import User, UserSession
from app.schemas.auth import BootstrapRequest, BootstrapStatus, ChangePasswordRequest, LoginRequest, MeResponse
from app.services.auth import bootstrap_available, bootstrap_owner, change_password, login, logout, profile

router = APIRouter(prefix="/auth")


@router.get("/bootstrap-status", response_model=BootstrapStatus)
def read_bootstrap_status(db: Session = Depends(get_db)) -> dict:
    return bootstrap_available(db)


@router.post("/bootstrap", response_model=MeResponse, status_code=201)
def create_first_owner(payload: BootstrapRequest, db: Session = Depends(get_db)) -> dict:
    return bootstrap_owner(db, name=payload.name, mobile=payload.mobile, password=payload.password)


@router.post("/login")
def sign_in(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    token = login(db, mobile=payload.mobile, password=payload.password, user_agent=request.headers.get("user-agent"))
    apply_session_cookie(response, token)
    return {"detail": "Signed in."}


@router.post("/logout")
def sign_out(
    db: Session = Depends(get_db),
    current: tuple[User, UserSession] = Depends(get_current_user),
) -> JSONResponse:
    user, session = current
    logout(db, user, session)
    body = JSONResponse(status_code=200, content={"detail": "Signed out."})
    clear_session_cookie(body)
    return body


@router.get("/me", response_model=MeResponse)
def current_user(
    db: Session = Depends(get_db),
    current: tuple[User, UserSession] = Depends(get_current_user),
) -> dict:
    user, _session = current
    return profile(db, user)


@router.post("/change-password")
def replace_password(
    payload: ChangePasswordRequest,
    db: Session = Depends(get_db),
    current: tuple[User, UserSession] = Depends(get_current_user),
) -> dict:
    user, session = current
    change_password(
        db,
        user,
        session,
        current_password=payload.current_password,
        new_password=payload.new_password,
    )
    return {"detail": "Password changed."}
