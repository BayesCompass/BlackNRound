from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import require_module
from app.db.session import get_db
from app.schemas.crm import EnquiryCallCreate, EnquiryCreate, EnquiryList, EnquiryRead
from app.services.crm import CrmError, EnquiryService

router = APIRouter(prefix="/enquiries", dependencies=[Depends(require_module("crm"))])


def _service(db: Session) -> EnquiryService:
    return EnquiryService(db)


def _call(action):
    try:
        return action()
    except CrmError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("", response_model=EnquiryList)
def list_enquiries(
    called: str = "all",
    source: str | None = None,
    q: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
) -> EnquiryList:
    return _call(
        lambda: _service(db).list_enquiries(
            called=called,
            source=source,
            q=q,
            date_from=date_from,
            date_to=date_to,
        )
    )


@router.post("", response_model=EnquiryRead, status_code=201)
def create_enquiry(payload: EnquiryCreate, db: Session = Depends(get_db)) -> EnquiryRead:
    return _call(lambda: _service(db).create_enquiry(payload))


@router.post("/{enquiry_id}/mark-called", response_model=EnquiryRead)
def mark_called(enquiry_id: int, db: Session = Depends(get_db)) -> EnquiryRead:
    return _call(lambda: _service(db).mark_called(enquiry_id))


@router.post("/{enquiry_id}/calls", response_model=EnquiryRead, status_code=201)
def add_call(enquiry_id: int, payload: EnquiryCallCreate, db: Session = Depends(get_db)) -> EnquiryRead:
    return _call(lambda: _service(db).add_call(enquiry_id, payload))
