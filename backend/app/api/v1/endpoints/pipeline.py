from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import require_module
from app.db.session import get_db
from app.schemas.crm import (
    PipelineAccountCreate,
    PipelineAccountRead,
    PipelineAccountUpdate,
    PipelineCallCreate,
    PipelineList,
    PipelineSettingsRead,
    PipelineSettingsUpdate,
)
from app.services.crm import CrmError, PipelineService

router = APIRouter(prefix="/pipeline", dependencies=[Depends(require_module("crm"))])


def _service(db: Session) -> PipelineService:
    return PipelineService(db)


def _call(action):
    try:
        return action()
    except CrmError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("", response_model=PipelineList)
def list_pipeline(q: str | None = None, db: Session = Depends(get_db)) -> PipelineList:
    return _call(lambda: _service(db).list_accounts(q))


@router.post("/accounts", response_model=PipelineAccountRead, status_code=201)
def create_account(payload: PipelineAccountCreate, db: Session = Depends(get_db)) -> PipelineAccountRead:
    return _call(lambda: _service(db).create_account(payload))


@router.post("/accounts/{account_id}/calls", response_model=PipelineAccountRead, status_code=201)
def add_call(
    account_id: int,
    payload: PipelineCallCreate,
    db: Session = Depends(get_db),
) -> PipelineAccountRead:
    return _call(lambda: _service(db).add_call(account_id, payload))


@router.patch("/accounts/{account_id}", response_model=PipelineAccountRead)
def update_account(
    account_id: int,
    payload: PipelineAccountUpdate,
    db: Session = Depends(get_db),
) -> PipelineAccountRead:
    return _call(lambda: _service(db).update_account(account_id, payload))


@router.patch("/settings", response_model=PipelineSettingsRead)
def update_settings(payload: PipelineSettingsUpdate, db: Session = Depends(get_db)) -> PipelineSettingsRead:
    return _call(lambda: _service(db).update_target(payload))
