from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.auth.dependencies import require_module, require_roles
from app.db.session import get_db
from app.models.access import User
from app.schemas.inward import CreditNoteIn, ExpenseIn, InwardBoard, PaymentIn, PurchaseInvoiceIn
from app.services import inward_admin, invoice_documents

router = APIRouter()

_POST_ROLES = ("owner", "manager", "accounts")


@router.get("/inward", response_model=InwardBoard, response_model_exclude_none=True)
def read_inward(db: Session = Depends(get_db), actor: User = Depends(require_module("inward"))) -> dict:
    return inward_admin.read_board(db, actor)


@router.post("/inward/documents", status_code=201)
async def upload_invoice_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_POST_ROLES)),
) -> dict:
    content = await file.read(invoice_documents.max_bytes() + 1)
    return invoice_documents.upload_invoice(db, actor, file.filename or "invoice", content)


@router.get("/inward/documents/{document_id}/file")
def download_invoice_document(
    document_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("inward")),
) -> FileResponse:
    document, path = invoice_documents.read_document(db, actor, document_id)
    return FileResponse(path, media_type=document.content_type, filename=document.original_name)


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
