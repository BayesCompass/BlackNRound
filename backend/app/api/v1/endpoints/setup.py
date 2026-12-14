from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.setup import ExpenseCreate, ExpenseWrite, SetupSnapshot
from app.services.setup import SetupError, SetupService

router = APIRouter(prefix="/setup")


def _service(db: Session) -> SetupService:
    return SetupService(db)


def _call(action):
    try:
        return action()
    except SetupError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("", response_model=SetupSnapshot)
def read_setup(db: Session = Depends(get_db)) -> SetupSnapshot:
    return _call(lambda: _service(db).snapshot())


@router.patch("/expenses/{expense_id}", response_model=SetupSnapshot)
def update_expense(expense_id: int, payload: ExpenseWrite, db: Session = Depends(get_db)) -> SetupSnapshot:
    return _call(lambda: _service(db).update_expense(expense_id, payload))


@router.post("/expenses", response_model=SetupSnapshot, status_code=201)
def create_expense(payload: ExpenseCreate, db: Session = Depends(get_db)) -> SetupSnapshot:
    return _call(lambda: _service(db).create_expense(payload))


@router.delete("/expenses/{expense_id}", response_model=SetupSnapshot)
def delete_expense(expense_id: int, db: Session = Depends(get_db)) -> SetupSnapshot:
    return _call(lambda: _service(db).delete_expense(expense_id))


@router.post("/steps/{step_key}/skip", response_model=SetupSnapshot)
def skip_step(step_key: str, db: Session = Depends(get_db)) -> SetupSnapshot:
    return _call(lambda: _service(db).skip_step(step_key))


@router.post("/steps/{step_key}/resume", response_model=SetupSnapshot)
def resume_step(step_key: str, db: Session = Depends(get_db)) -> SetupSnapshot:
    return _call(lambda: _service(db).resume_step(step_key))


@router.post("/steps/{step_key}/complete", response_model=SetupSnapshot)
def complete_step(step_key: str, db: Session = Depends(get_db)) -> SetupSnapshot:
    return _call(lambda: _service(db).complete_step(step_key))
