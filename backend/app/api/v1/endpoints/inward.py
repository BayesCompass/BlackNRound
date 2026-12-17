from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import require_module, require_roles
from app.db.session import get_db
from app.models.access import User
from app.schemas.inward import CreditNoteIn, ExpenseIn, InwardBoard, PaymentIn, PurchaseInvoiceIn
from app.services import inward_admin

router = APIRouter()

_POST_ROLES = ("owner", "manager", "accounts")


@router.get("/inward", response_model=InwardBoard, response_model_exclude_none=True)
def read_inward(db: Session = Depends(get_db), actor: User = Depends(require_module("inward"))) -> dict:
    return inward_admin.read_board(db, actor)


@router.post("/inward/invoices", response_model=InwardBoard, status_code=201, response_model_exclude_none=True)
def post_invoice(
    payload: PurchaseInvoiceIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_POST_ROLES)),
) -> dict:
    return inward_admin.post_invoice(db, actor, payload)


@router.post(
    "/inward/invoices/{invoice_id}/payments",
    response_model=InwardBoard,
    response_model_exclude_none=True,
)
def record_payment(
    invoice_id: int,
    payload: PaymentIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_POST_ROLES)),
) -> dict:
    return inward_admin.record_payment(db, actor, invoice_id, payload)


@router.post("/inward/credit-notes", response_model=InwardBoard, status_code=201, response_model_exclude_none=True)
def record_credit_note(
    payload: CreditNoteIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_POST_ROLES)),
) -> dict:
    return inward_admin.record_credit_note(db, actor, payload)


@router.post("/inward/expenses", response_model=InwardBoard, status_code=201, response_model_exclude_none=True)
def add_expense(
    payload: ExpenseIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_POST_ROLES)),
) -> dict:
    return inward_admin.add_expense(db, actor, payload)
