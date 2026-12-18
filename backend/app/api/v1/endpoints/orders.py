from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import require_module, require_owner, require_roles
from app.db.session import get_db
from app.models.access import User
from app.schemas.orders import (
    OpeningStockIn,
    OrderPaymentIn,
    OrderStatusIn,
    PurchaseOrderIn,
    PurchaseOrderUpdate,
    SalesOrderBillIn,
    SalesOrderEmailIn,
    SalesOrderIn,
    SalesOrderUpdate,
)
from app.services import billing_admin, opening_stock, orders_admin

router = APIRouter()

_POST_ROLES = ("owner", "manager", "accounts")


@router.get("/locations/{location_id}/opening-stock")
def read_opening_stock(
    location_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_owner),
) -> dict:
    return opening_stock.read_opening_stock(db, actor, location_id)


@router.post("/locations/{location_id}/opening-stock")
def save_opening_stock(
    location_id: int,
    payload: OpeningStockIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_owner),
) -> dict:
    return opening_stock.save_opening_stock(db, actor, location_id, payload)


@router.get("/orders")
def read_orders(db: Session = Depends(get_db), actor: User = Depends(require_module("inward"))) -> dict:
    return orders_admin.read_orders(db, actor)


@router.get("/orders/customers")
def search_order_customers(
    q: str = "",
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("inward")),
) -> dict:
    return billing_admin.search_customers(db, actor, q)


@router.post("/orders/purchase", status_code=201)
def create_purchase_order(
    payload: PurchaseOrderIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_POST_ROLES)),
) -> dict:
    return orders_admin.create_purchase_order(db, actor, payload)


@router.patch("/orders/purchase/{order_id}")
def update_purchase_order(
    order_id: int,
    payload: PurchaseOrderUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_POST_ROLES)),
) -> dict:
    return orders_admin.update_purchase_order(db, actor, order_id, payload)


@router.post("/orders/purchase/{order_id}/status")
def change_purchase_status(
    order_id: int,
    payload: OrderStatusIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_POST_ROLES)),
) -> dict:
    return orders_admin.change_purchase_status(db, actor, order_id, payload)


@router.post("/orders/purchase/{order_id}/payments")
def pay_purchase_order(
    order_id: int,
    payload: OrderPaymentIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_POST_ROLES)),
) -> dict:
    return orders_admin.pay_purchase_order(db, actor, order_id, payload)


@router.get("/orders/purchase/{order_id}/receive")
def receive_prefill(
    order_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("inward")),
) -> dict:
    return orders_admin.receive_prefill(db, actor, order_id)


@router.post("/orders/sales", status_code=201)
def create_sales_order(
    payload: SalesOrderIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_POST_ROLES)),
) -> dict:
    return orders_admin.create_sales_order(db, actor, payload)


@router.patch("/orders/sales/{order_id}")
def update_sales_order(
    order_id: int,
    payload: SalesOrderUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_POST_ROLES)),
) -> dict:
    return orders_admin.update_sales_order(db, actor, order_id, payload)


@router.post("/orders/sales/{order_id}/status")
def change_sales_status(
    order_id: int,
    payload: OrderStatusIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_POST_ROLES)),
) -> dict:
    return orders_admin.change_sales_status(db, actor, order_id, payload)


@router.post("/orders/sales/{order_id}/payments")
def pay_sales_order(
    order_id: int,
    payload: OrderPaymentIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_POST_ROLES)),
) -> dict:
    return orders_admin.pay_sales_order(db, actor, order_id, payload)


@router.post("/orders/sales/{order_id}/email")
def send_sales_order_email(
    order_id: int,
    payload: SalesOrderEmailIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_POST_ROLES)),
) -> dict:
    return orders_admin.send_sales_order_email(db, actor, order_id, payload)


@router.post("/orders/sales/{order_id}/bill")
def bill_sales_order(
    order_id: int,
    payload: SalesOrderBillIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("billing")),
) -> dict:
    return orders_admin.bill_sales_order(db, actor, order_id, payload)
