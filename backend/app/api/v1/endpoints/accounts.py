from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import require_module
from app.db.session import get_db
from app.models.access import User
from app.schemas.accounts import GstSave
from app.services import gst_summary

router = APIRouter()


@router.get("/accounts/gst")
def read_gst_summary(
    period: str | None = Query(default=None),
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("accounts")),
) -> dict:
    return gst_summary.read_gst(db, actor, period)


@router.put("/accounts/gst")
def save_gst_summary(
    payload: GstSave,
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("accounts")),
) -> dict:
    return gst_summary.save_gst(db, actor, payload)
