from fastapi import APIRouter, Depends, Query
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


@router.get("/complaints/purchase-history")
def read_complaint_purchase_history(
    customer_id: int | None = Query(default=None),
    phone: str | None = Query(default=None),
    page: int = Query(default=1),
    page_size: int = Query(default=20),
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("complaints")),
) -> dict:
    return billing_admin.purchase_history(
        db,
        actor,
        customer_id=customer_id,
        phone=phone,
        page=page,
        page_size=page_size,
    )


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
