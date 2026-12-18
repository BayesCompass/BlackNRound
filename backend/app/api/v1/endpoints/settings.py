from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import require_action, require_owner
from app.db.session import get_db
from app.models.access import User
from app.schemas.settings import (
    BillingRulesUpdate,
    BusinessRead,
    BusinessUpdate,
    GstUpdate,
    LogoUpdate,
    SupplierList,
    SupplierRead,
    SupplierWrite,
    WizardFinish,
)
from app.services import settings_admin

router = APIRouter()


@router.get("/settings/business", response_model=BusinessRead)
def read_business(db: Session = Depends(get_db), actor: User = Depends(require_owner)) -> dict:
    return settings_admin.read_business(db, actor)


@router.put("/settings/business", response_model=BusinessRead)
def update_business(
    payload: BusinessUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_owner),
) -> dict:
    return settings_admin.update_business(db, actor, payload)


@router.get("/settings/billing-rules")
def read_billing_rules(db: Session = Depends(get_db), actor: User = Depends(require_owner)) -> dict:
    return settings_admin.read_billing_rules(db, actor)


@router.put("/settings/billing-rules")
def update_billing_rules(
    payload: BillingRulesUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_owner),
) -> dict:
    return settings_admin.update_billing_rules(db, actor, payload)


@router.put("/settings/gst", response_model=BusinessRead)
def update_gst(
    payload: GstUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_owner),
) -> dict:
    return settings_admin.update_gst(db, actor, payload)


@router.put("/settings/logo", response_model=BusinessRead)
def update_logo(
    payload: LogoUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_owner),
) -> dict:
    return settings_admin.update_logo(db, actor, payload)


@router.delete("/settings/logo", response_model=BusinessRead)
def remove_logo(db: Session = Depends(get_db), actor: User = Depends(require_owner)) -> dict:
    return settings_admin.remove_logo(db, actor)


@router.post("/settings/wizard", response_model=BusinessRead)
def finish_wizard(
    payload: WizardFinish,
    db: Session = Depends(get_db),
    actor: User = Depends(require_owner),
) -> dict:
    return settings_admin.finish_wizard(db, actor, payload)


@router.get("/suppliers", response_model=SupplierList)
def list_suppliers(
    db: Session = Depends(get_db),
    actor: User = Depends(require_action("suppliers")),
) -> dict:
    return settings_admin.list_suppliers(db, actor)


@router.post("/suppliers", response_model=SupplierRead, status_code=201)
def create_supplier(
    payload: SupplierWrite,
    db: Session = Depends(get_db),
    actor: User = Depends(require_action("suppliers")),
) -> dict:
    return settings_admin.create_supplier(db, actor, payload)


@router.patch("/suppliers/{supplier_id}", response_model=SupplierRead)
def update_supplier(
    supplier_id: int,
    payload: SupplierWrite,
    db: Session = Depends(get_db),
    actor: User = Depends(require_action("suppliers")),
) -> dict:
    return settings_admin.update_supplier(db, actor, supplier_id, payload)
