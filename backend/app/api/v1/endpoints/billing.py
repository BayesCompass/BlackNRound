from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.auth.dependencies import require_module
from app.db.session import get_db
from app.models.access import User
from app.schemas.billing import BillCreate, LostSaleCreate
from app.services import billing_admin

router = APIRouter()


@router.get("/billing")
def read_billing(db: Session = Depends(get_db), actor: User = Depends(require_module("billing"))) -> dict:
    return billing_admin.read_board(db, actor)


@router.get("/billing/customer-search")
def search_customers(
    q: str = "",
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("billing")),
) -> dict:
    return billing_admin.search_customers(db, actor, q)


@router.get("/billing/customer-records/{customer_id}")
def read_customer_record(
    customer_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("billing")),
) -> dict:
    return billing_admin.read_customer(db, actor, customer_id)


@router.get("/billing/customers/{phone}")
def read_customer(
    phone: str,
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("billing")),
) -> dict:
    return billing_admin.lookup_customer(db, actor, phone)


@router.get("/billing/vehicles/{vehicle_no}")
def read_vehicle(
    vehicle_no: str,
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("billing")),
) -> dict:
    return billing_admin.lookup_vehicle(db, actor, vehicle_no)


@router.get("/billing/bills")
def read_bills(db: Session = Depends(get_db), actor: User = Depends(require_module("billing"))) -> dict:
    return billing_admin.list_bills(db, actor)


@router.post("/billing/bills")
def post_bill(
    payload: BillCreate,
    response: Response,
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("billing")),
) -> dict:
    invoice, created = billing_admin.create_bill(db, actor, payload)
    response.status_code = 201 if created else 200
    return invoice


@router.get("/billing/bills/{bill_id}")
def read_bill(
    bill_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("billing")),
) -> dict:
    return billing_admin.read_bill(db, actor, bill_id)


@router.post("/billing/lost-sales", status_code=201)
def post_lost_sale(
    payload: LostSaleCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("billing")),
) -> dict:
    return billing_admin.save_lost_sale(db, actor, payload)
