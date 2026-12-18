from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import require_module
from app.db.session import get_db
from app.models.access import User
from app.services import dashboard_read

router = APIRouter()


@router.get("/dashboard")
def read_dashboard(db: Session = Depends(get_db), actor: User = Depends(require_module("dashboard"))) -> dict:
    return dashboard_read.read_dashboard(db, actor)
