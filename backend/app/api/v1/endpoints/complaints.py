from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import require_module
from app.db.session import get_db
from app.models.access import User
from app.schemas.billing import ComplaintCreate, ComplaintUpdate
from app.services import billing_admin, complaints_admin

router = APIRouter()


@router.get("/complaints")
def read_complaints(db: Session = Depends(get_db), actor: User = Depends(require_module("complaints"))) -> dict:
    return complaints_admin.read_board(db, actor)


@router.get("/complaints/customers")
def search_complaint_customers(
    q: str = "",
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("complaints")),
) -> dict:
    return billing_admin.search_customers(db, actor, q)


@router.post("/complaints", status_code=201)
def post_complaint(
    payload: ComplaintCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("complaints")),
) -> dict:
    return complaints_admin.create_complaint(db, actor, payload)


@router.patch("/complaints/{complaint_id}")
def patch_complaint(
    complaint_id: int,
    payload: ComplaintUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("complaints")),
) -> dict:
    return complaints_admin.update_complaint(db, actor, complaint_id, payload)
