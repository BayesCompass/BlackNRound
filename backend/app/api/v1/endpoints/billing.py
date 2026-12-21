from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.auth.dependencies import require_module
from app.db.session import get_db
from app.models.access import User
from app.schemas.billing import BillCreate, LostSaleCreate
from app.services import billing_admin
from app.services.billing_admin import _reg_key
from app.services.customer_intelligence import customer_purchase_insights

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


@router.get("/billing/purchase-history")
def read_purchase_history(
    customer_id: int | None = Query(default=None),
    phone: str | None = Query(default=None),
    page: int = Query(default=1),
    page_size: int = Query(default=20),
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("billing")),
) -> dict:
    return billing_admin.purchase_history(
        db,
        actor,
        customer_id=customer_id,
        phone=phone,
        page=page,
        page_size=page_size,
    )


@router.get("/billing/customers/{customer_id}/intelligence")
def read_customer_intelligence(
    customer_id: int,
    size: str | None = Query(default=None),
    vehicle_no: str | None = Query(default=None),
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("billing")),
) -> dict:
    selected_size = size.strip() if size and size.strip() else None
    selected_vehicle = _reg_key(vehicle_no) if vehicle_no and vehicle_no.strip() else None
    return customer_purchase_insights(
        db,
        actor,
        customer_id,
        size=selected_size,
        vehicle_no=selected_vehicle or None,
    )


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
