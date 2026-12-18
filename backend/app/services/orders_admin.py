"""Purchase orders and customer sales orders.

Purchase orders do not add stock. Customer orders do not deduct stock.
Receiving and billing stay on the existing inward and billing writers.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.errors import AuthFailure
from app.models.access import User
from app.models.billing import DISCOUNT_REASONS, SEGMENTS, Customer, SalesBill
from app.models.inventory import PurchaseInvoice, StockLot
from app.models.orders import (
    OrderSequence,
    PurchaseOrder,
    PurchaseOrderEvent,
    PurchaseOrderLine,
    PurchaseOrderPayment,
    SalesOrder,
    SalesOrderEmail,
    SalesOrderEvent,
    SalesOrderLine,
    SalesOrderPayment,
)
from app.models.products import CatalogueBrand, GstCategory, Product, TyreSize
from app.models.settings import Supplier
from app.schemas.billing import BillCreate, BillLineIn
from app.schemas.orders import (
    OrderPaymentIn,
    OrderStatusIn,
    PurchaseOrderIn,
    PurchaseOrderUpdate,
    SalesOrderBillIn,
    SalesOrderEmailIn,
    SalesOrderIn,
    SalesOrderUpdate,
)
from app.services import billing_admin
from app.services.auth import _record, _workshop_id
from app.services.email_provider import EmailNotConfigured, EmailSendFailed, provider_name, send_mail
from app.services.inventory import grouped_gst, money
from app.services.payment_methods import PAYMENT_METHOD_HINT, PAYMENT_METHODS, normalize_payment_method
from app.services.products_admin import apply_due_prices, ensure_catalogue
from app.utils.dates import workshop_today

_ZONE = ZoneInfo("Asia/Kolkata")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PAY_MODES = PAYMENT_METHODS

_PO_NEXT = {
    "Draft": {"Placed", "Cancelled"},
    "Placed": {"Confirmed by Supplier", "Delayed", "Cancelled"},
    "Confirmed by Supplier": {"Delayed", "Cancelled"},
    "Delayed": {"Confirmed by Supplier", "Cancelled"},
    "Partially Received": {"Delayed"},
    "Received": set(),
    "Cancelled": set(),
}
_SO_NEXT = {
    "Order Placed": {"Payment Pending", "Partially Paid", "Confirmed", "Cancelled"},
    "Payment Pending": {"Partially Paid", "Confirmed", "Cancelled"},
    "Partially Paid": {"Confirmed", "Cancelled"},
    "Confirmed": {"Processing", "Cancelled"},
    "Processing": {"Ready for Delivery", "Cancelled"},
    "Ready for Delivery": {"Dispatched", "Cancelled"},
    "Dispatched": {"Delivered"},
    "Delivered": set(),
    "Cancelled": set(),
}
_SO_EDIT = {"Order Placed", "Payment Pending", "Partially Paid", "Confirmed"}
_PO_RECEIVE = {"Placed", "Confirmed by Supplier", "Partially Received", "Delayed"}


def read_orders(db: Session, actor: User) -> dict:
    workshop_id = actor.dealer_setup_id
    ensure_catalogue(db, workshop_id)
    apply_due_prices(db, workshop_id)
    return {
        "purchase_orders": [_purchase_payload(db, row) for row in _purchase_orders(db, workshop_id)],
        "sales_orders": [_sales_payload(db, row) for row in _sales_orders(db, workshop_id)],
        "email_configured": provider_name() == "smtp",
        "products": _products(db, workshop_id),
        "suppliers": [
            {
                "id": row.id,
                "name": row.name,
                "gstin": row.gstin,
                "phone": row.phone,
                "email": row.email,
                "credit_days": row.credit_days,
                "brands": list(row.brands or []),
            }
            for row in db.query(Supplier).filter(Supplier.dealer_setup_id == workshop_id).order_by(Supplier.name).all()
        ],
    }


def create_purchase_order(db: Session, actor: User, payload: PurchaseOrderIn) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    key = _key(payload.idempotency_key)
    existing = _purchase_by_key(db, workshop_id, key)
    if existing is not None:
        return {"order": _purchase_payload(db, existing), "replayed": True}
    if payload.status not in {"Draft", "Placed"}:
        raise AuthFailure(422, "A new purchase order starts as Draft or Placed.")
    supplier = _supplier(db, workshop_id, payload.supplier_id)
    lines = _purchase_lines(db, workshop_id, supplier, payload.lines)
    total = money(sum((money(line["unit_cost"] * line["quantity"]) for line in lines), Decimal("0")))
    order = PurchaseOrder(
        dealer_setup_id=workshop_id,
        supplier_id=supplier.id,
        number=_next_number(db, workshop_id, "purchase", "PO"),
        idempotency_key=key,
        ordered_at=payload.ordered_at or datetime.now(UTC),
        expected_at=payload.expected_at,
        status=payload.status,
        notes=payload.notes.strip(),
        total_amount=total,
        paid_amount=Decimal("0"),
        created_by=actor.id,
    )
    db.add(order)
    try:
        db.flush()
    except IntegrityError as exc:
        raise AuthFailure(409, "That purchase order was already saved.") from exc
    for line in lines:
        db.add(
            PurchaseOrderLine(
                order_id=order.id,
                product_id=line["product_id"],
                quantity=line["quantity"],
                received_quantity=0,
                unit_cost=line["unit_cost"],
            )
        )
    _purchase_event(db, order, "", order.status, "Purchase order created", actor.id)
    _record(db, workshop_id, "purchase_order.created", f"Purchase order {order.number}", actor_id=actor.id, subject_id=None)
    db.flush()
    return {"order": _purchase_payload(db, order), "replayed": False}


def update_purchase_order(db: Session, actor: User, order_id: int, payload: PurchaseOrderUpdate) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    order = _purchase(db, workshop_id, order_id, lock=True)
    if order.status != "Draft":
        raise AuthFailure(422, "Only a draft purchase order can be edited.")
    if payload.expected_at is not None:
        order.expected_at = payload.expected_at
    if payload.notes is not None:
        order.notes = payload.notes.strip()
    if payload.lines is not None:
        supplier = _supplier(db, workshop_id, order.supplier_id)
        lines = _purchase_lines(db, workshop_id, supplier, payload.lines)
        db.query(PurchaseOrderLine).filter(PurchaseOrderLine.order_id == order.id).delete(synchronize_session=False)
        for line in lines:
            db.add(
                PurchaseOrderLine(
                    order_id=order.id,
                    product_id=line["product_id"],
                    quantity=line["quantity"],
                    unit_cost=line["unit_cost"],
                )
            )
        order.total_amount = money(sum((money(line["unit_cost"] * line["quantity"]) for line in lines), Decimal("0")))
        if order.paid_amount > order.total_amount:
            raise AuthFailure(422, "The order total cannot fall below the amount already paid.")
    _purchase_event(db, order, order.status, order.status, "Draft updated", actor.id)
    _record(db, workshop_id, "purchase_order.updated", f"Purchase order {order.number} updated", actor_id=actor.id, subject_id=None)
    db.flush()
    return {"order": _purchase_payload(db, order)}


def change_purchase_status(db: Session, actor: User, order_id: int, payload: OrderStatusIn) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    order = _purchase(db, workshop_id, order_id, lock=True)
    target = payload.status.strip()
    if target not in _PO_NEXT.get(order.status, set()):
        raise AuthFailure(422, "That purchase-order status change is not allowed.")
    previous = order.status
    order.status = target
    _purchase_event(db, order, previous, target, payload.detail.strip() or f"Status changed to {target}", actor.id)
    _record(db, workshop_id, "purchase_order.updated", f"{order.number} is {target}", actor_id=actor.id, subject_id=None)
    db.flush()
    return {"order": _purchase_payload(db, order)}


def pay_purchase_order(db: Session, actor: User, order_id: int, payload: OrderPaymentIn) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    key = _key(payload.idempotency_key)
    replay = (
        db.query(PurchaseOrderPayment)
        .filter(PurchaseOrderPayment.dealer_setup_id == workshop_id, PurchaseOrderPayment.idempotency_key == key)
        .one_or_none()
    )
    if replay is not None:
        order = _purchase(db, workshop_id, replay.order_id, lock=False)
        return {"order": _purchase_payload(db, order), "replayed": True}
    order = _purchase(db, workshop_id, order_id, lock=True)
    if order.status in {"Cancelled", "Draft"}:
        raise AuthFailure(422, "Record a payment after the purchase order is placed.")
    amount = money(payload.amount)
    if amount <= 0:
        raise AuthFailure(422, "Enter the payment amount.")
    mode = normalize_payment_method(payload.mode)
    if mode not in _PAY_MODES:
        raise AuthFailure(422, PAYMENT_METHOD_HINT)
    outstanding = money(order.total_amount - order.paid_amount)
    if amount > outstanding:
        raise AuthFailure(422, "The payment is more than the outstanding balance.")
    db.add(
        PurchaseOrderPayment(
            dealer_setup_id=workshop_id,
            order_id=order.id,
            amount=amount,
            mode=mode,
            reference=payload.reference.strip(),
            idempotency_key=key,
            paid_on=workshop_today(),
            actor_user_id=actor.id,
        )
    )
    order.paid_amount = money(order.paid_amount + amount)
    try:
        db.flush()
    except IntegrityError as exc:
        raise AuthFailure(409, "That payment was already recorded.") from exc
    _purchase_event(db, order, order.status, order.status, f"Payment {amount}", actor.id)
    _record(db, workshop_id, "purchase_order.payment", f"Payment on {order.number}", actor_id=actor.id, subject_id=None)
    return {"order": _purchase_payload(db, order), "replayed": False}


def receive_prefill(db: Session, actor: User, order_id: int) -> dict:
    order = _purchase(db, actor.dealer_setup_id, order_id, lock=False)
    if order.status not in _PO_RECEIVE:
        raise AuthFailure(422, "This purchase order is not ready to receive.")
    payload = _purchase_payload(db, order)
    lines = [line for line in payload["lines"] if line["outstanding"] > 0]
    if not lines:
        raise AuthFailure(422, "Every ordered tyre has already been received.")
    return {"order": payload, "lines": lines}


def apply_purchase_receipt(db: Session, actor: User, invoice: PurchaseInvoice, receipts: list[tuple[int, int]]) -> None:
    """Increase received quantities after inward has already written the lots."""
    if invoice.purchase_order_id is None:
        return
    order = _purchase(db, invoice.dealer_setup_id, invoice.purchase_order_id, lock=True)
    if order.status not in _PO_RECEIVE:
        raise AuthFailure(422, "This purchase order cannot receive more tyres.")
    if order.supplier_id != invoice.supplier_id:
        raise AuthFailure(422, "The invoice supplier does not match the purchase order.")
    lines = {
        row.id: row
        for row in db.query(PurchaseOrderLine).filter(PurchaseOrderLine.order_id == order.id).with_for_update().all()
    }
    from app.models.inventory import PurchaseLine

    posted = db.query(PurchaseLine).filter(PurchaseLine.invoice_id == invoice.id).all()
    added: dict[int, int] = {}
    for line_id, quantity in receipts:
        line = lines.get(line_id)
        if line is None:
            raise AuthFailure(422, "That purchase-order line is not on this order.")
        match = next((row for row in posted if row.purchase_order_line_id == line_id), None)
        if match is None or match.product_id != line.product_id:
            raise AuthFailure(422, "The received product does not match the purchase order.")
        added[line_id] = added.get(line_id, 0) + quantity
    for line_id, quantity in added.items():
        line = lines[line_id]
        outstanding = line.quantity - line.received_quantity
        if quantity > outstanding:
            raise AuthFailure(422, "Received quantity is more than the outstanding purchase-order quantity.")
        line.received_quantity += quantity
    previous = order.status
    fully = all(line.received_quantity >= line.quantity for line in lines.values())
    order.status = "Received" if fully else "Partially Received"
    if order.status != previous:
        _purchase_event(db, order, previous, order.status, f"Received on invoice {invoice.invoice_number}", actor.id)
    db.flush()


def create_sales_order(db: Session, actor: User, payload: SalesOrderIn) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    key = _key(payload.idempotency_key)
    existing = (
        db.query(SalesOrder)
        .filter(SalesOrder.dealer_setup_id == workshop_id, SalesOrder.idempotency_key == key)
        .one_or_none()
    )
    if existing is not None:
        return {"order": _sales_payload(db, existing), "replayed": True}
    ensure_catalogue(db, workshop_id)
    apply_due_prices(db, workshop_id)
    name = payload.customer_name.strip()
    if not name:
        raise AuthFailure(422, "Enter the customer name.")
    phone = _optional_phone(payload.phone)
    email = payload.email.strip()
    if email and not _EMAIL.fullmatch(email):
        raise AuthFailure(422, "Enter a valid email address.")
    segment = payload.segment if payload.segment in SEGMENTS else "Private"
    if payload.company_name.strip() and segment == "Private":
        segment = "Fleet"
    lines, totals = _sales_lines(db, workshop_id, payload.lines, payload.discount_percent, payload.discount_reason)
    customer = _customer(db, workshop_id, name, phone, email, segment, payload.customer_id)
    if phone is None:
        phone = customer.mobile
    status = "Payment Pending" if payload.payment_pending else "Order Placed"
    order = SalesOrder(
        dealer_setup_id=workshop_id,
        customer_id=customer.id,
        number=_next_number(db, workshop_id, "sales", "SO"),
        idempotency_key=key,
        customer_name=name,
        phone=phone,
        email=email,
        company_name=payload.company_name.strip(),
        customer_details=payload.customer_details.strip(),
        segment=segment,
        ordered_at=payload.ordered_at or datetime.now(UTC),
        fulfil_at=payload.fulfil_at,
        status=status,
        notes=payload.notes.strip(),
        discount_percent=totals["discount_percent"],
        discount_reason=totals["discount_reason"],
        taxable_amount=totals["taxable"],
        gst_amount=totals["gst"],
        total_amount=totals["total"],
        paid_amount=Decimal("0"),
        created_by=actor.id,
    )
    db.add(order)
    try:
        db.flush()
    except IntegrityError as exc:
        raise AuthFailure(409, "That customer order was already saved.") from exc
    for line in lines:
        db.add(
            SalesOrderLine(
                order_id=order.id,
                product_id=line["product_id"],
                quantity=line["quantity"],
                unit_price=line["unit_price"],
                gst_rate=line["gst_rate"],
            )
        )
    _sales_event(db, order, "", status, "Customer order created", actor.id)
    _record(db, workshop_id, "sales_order.created", f"Sales order {order.number}", actor_id=actor.id, subject_id=None)
    db.flush()
    return {"order": _sales_payload(db, order), "replayed": False}


def update_sales_order(db: Session, actor: User, order_id: int, payload: SalesOrderUpdate) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    order = _sales(db, workshop_id, order_id, lock=True)
    if order.status not in _SO_EDIT or order.sales_bill_id is not None:
        raise AuthFailure(422, "This customer order can no longer be edited.")
    if payload.customer_name is not None:
        name = payload.customer_name.strip()
        if not name:
            raise AuthFailure(422, "Enter the customer name.")
        order.customer_name = name
    if payload.phone is not None:
        order.phone = _optional_phone(payload.phone)
    if payload.email is not None:
        email = payload.email.strip()
        if email and not _EMAIL.fullmatch(email):
            raise AuthFailure(422, "Enter a valid email address.")
        order.email = email
    if payload.company_name is not None:
        order.company_name = payload.company_name.strip()
    if payload.customer_details is not None:
        order.customer_details = payload.customer_details.strip()
    if payload.fulfil_at is not None:
        order.fulfil_at = payload.fulfil_at
    if payload.notes is not None:
        order.notes = payload.notes.strip()
    discount = order.discount_percent if payload.discount_percent is None else payload.discount_percent
    reason = order.discount_reason if payload.discount_reason is None else payload.discount_reason
    if payload.lines is not None or payload.discount_percent is not None:
        current = payload.lines
        if current is None:
            current = [
                type("Line", (), {"product_id": row.product_id, "quantity": row.quantity, "unit_price": row.unit_price})()
                for row in db.query(SalesOrderLine).filter(SalesOrderLine.order_id == order.id)
            ]
        lines, totals = _sales_lines(db, workshop_id, current, discount, reason)
        if totals["total"] < order.paid_amount:
            raise AuthFailure(422, "The order total cannot fall below the amount already paid.")
        db.query(SalesOrderLine).filter(SalesOrderLine.order_id == order.id).delete(synchronize_session=False)
        for line in lines:
            db.add(
                SalesOrderLine(
                    order_id=order.id,
                    product_id=line["product_id"],
                    quantity=line["quantity"],
                    unit_price=line["unit_price"],
                    gst_rate=line["gst_rate"],
                )
            )
        order.discount_percent = totals["discount_percent"]
        order.discount_reason = totals["discount_reason"]
        order.taxable_amount = totals["taxable"]
        order.gst_amount = totals["gst"]
        order.total_amount = totals["total"]
    customer = _customer(db, workshop_id, order.customer_name, order.phone, order.email, order.segment, payload.customer_id or order.customer_id)
    order.customer_id = customer.id
    if order.phone is None:
        order.phone = customer.mobile
    _sales_event(db, order, order.status, order.status, "Order updated", actor.id)
    _record(db, workshop_id, "sales_order.updated", f"Sales order {order.number} updated", actor_id=actor.id, subject_id=None)
    db.flush()
    return {"order": _sales_payload(db, order)}


def change_sales_status(db: Session, actor: User, order_id: int, payload: OrderStatusIn) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    order = _sales(db, workshop_id, order_id, lock=True)
    target = payload.status.strip()
    if target not in _SO_NEXT.get(order.status, set()):
        raise AuthFailure(422, "That customer-order status change is not allowed.")
    previous = order.status
    order.status = target
    _sales_event(db, order, previous, target, payload.detail.strip() or f"Status changed to {target}", actor.id)
    _record(db, workshop_id, "sales_order.updated", f"{order.number} is {target}", actor_id=actor.id, subject_id=None)
    db.flush()
    return {"order": _sales_payload(db, order)}


def pay_sales_order(db: Session, actor: User, order_id: int, payload: OrderPaymentIn) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    key = _key(payload.idempotency_key)
    replay = (
        db.query(SalesOrderPayment)
        .filter(SalesOrderPayment.dealer_setup_id == workshop_id, SalesOrderPayment.idempotency_key == key)
        .one_or_none()
    )
    if replay is not None:
        return {"order": _sales_payload(db, _sales(db, workshop_id, replay.order_id, lock=False)), "replayed": True}
    order = _sales(db, workshop_id, order_id, lock=True)
    if order.status == "Cancelled":
        raise AuthFailure(422, "A cancelled order cannot take a payment.")
    amount = money(payload.amount)
    if amount <= 0:
        raise AuthFailure(422, "Enter the payment amount.")
    mode = normalize_payment_method(payload.mode)
    if mode not in _PAY_MODES:
        raise AuthFailure(422, PAYMENT_METHOD_HINT)
    outstanding = money(order.total_amount - order.paid_amount)
    if amount > outstanding:
        raise AuthFailure(422, "The payment is more than the outstanding balance.")
    db.add(
        SalesOrderPayment(
            dealer_setup_id=workshop_id,
            order_id=order.id,
            amount=amount,
            mode=mode,
            reference=payload.reference.strip(),
            idempotency_key=key,
            paid_on=workshop_today(),
            actor_user_id=actor.id,
        )
    )
    order.paid_amount = money(order.paid_amount + amount)
    try:
        db.flush()
    except IntegrityError as exc:
        raise AuthFailure(409, "That payment was already recorded.") from exc
    if order.status in {"Order Placed", "Payment Pending", "Partially Paid"}:
        previous = order.status
        order.status = "Confirmed" if order.paid_amount >= order.total_amount else "Partially Paid"
        if order.status != previous:
            _sales_event(db, order, previous, order.status, "Payment recorded", actor.id)
    else:
        _sales_event(db, order, order.status, order.status, f"Payment {amount}", actor.id)
    _record(db, workshop_id, "sales_order.payment", f"Payment on {order.number}", actor_id=actor.id, subject_id=None)
    db.flush()
    return {"order": _sales_payload(db, order), "replayed": False}


def bill_sales_order(db: Session, actor: User, order_id: int, payload: SalesOrderBillIn) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    order = _sales(db, workshop_id, order_id, lock=True)
    if order.sales_bill_id is not None:
        raise AuthFailure(409, "This customer order already has a bill.")
    if order.status == "Cancelled":
        raise AuthFailure(422, "A cancelled order cannot be billed.")
    if order.status not in {"Ready for Delivery", "Dispatched", "Delivered"}:
        raise AuthFailure(422, "Bill the order when it is ready for delivery.")
    if money(order.paid_amount) != money(order.total_amount):
        raise AuthFailure(422, "Collect the outstanding balance before billing.")
    lines = db.query(SalesOrderLine).filter(SalesOrderLine.order_id == order.id).order_by(SalesOrderLine.id).all()
    mode = _bill_payment_mode(db, order, payload.payment_mode)
    invoice, _created = billing_admin.create_bill(
        db,
        actor,
        BillCreate(
            idempotency_key=f"sales-order-{order.id}",
            customer_id=order.customer_id,
            phone=order.phone,
            name=order.customer_name,
            segment=order.segment,
            payment_mode=mode,
            paid_amount=order.total_amount,
            email=order.email or None,
            discount_percent=order.discount_percent,
            discount_reason=order.discount_reason or None,
            lines=[BillLineIn(product_id=line.product_id, quantity=line.quantity, price=line.unit_price) for line in lines],
        ),
    )
    bill = db.get(SalesBill, int(invoice["id"]))
    if bill is None or bill.dealer_setup_id != workshop_id:
        raise AuthFailure(409, "The bill could not be linked to this order.")
    taken = db.query(SalesOrder.id).filter(SalesOrder.sales_bill_id == bill.id, SalesOrder.id != order.id).first()
    if taken is not None:
        raise AuthFailure(409, "This customer order already has a bill.")
    order.sales_bill_id = bill.id
    _sales_event(db, order, order.status, order.status, f"Billed as {bill.number}", actor.id)
    _record(db, workshop_id, "sales_order.billed", f"{order.number} billed as {bill.number}", actor_id=actor.id, subject_id=None)
    db.flush()
    return {"order": _sales_payload(db, order), "bill": invoice}


def send_sales_order_email(db: Session, actor: User, order_id: int, payload: SalesOrderEmailIn) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    key = _key(payload.idempotency_key)
    replay = (
        db.query(SalesOrderEmail)
        .filter(SalesOrderEmail.dealer_setup_id == workshop_id, SalesOrderEmail.idempotency_key == key)
        .one_or_none()
    )
    order = _sales(db, workshop_id, order_id, lock=True)
    if replay is not None:
        if replay.order_id != order.id:
            raise AuthFailure(409, "That email attempt belongs to another order.")
        _settle_stale_email(replay)
        db.flush()
        return {"order": _sales_payload(db, order), "attempt": _email_payload(replay), "replayed": True}
    recipient = order.email.strip()
    if not recipient or not _EMAIL.fullmatch(recipient):
        raise AuthFailure(422, "Enter a valid email address.")
    subject, body = _email_body(db, order)
    attempt = SalesOrderEmail(
        dealer_setup_id=workshop_id,
        order_id=order.id,
        kind="order_received",
        recipient=recipient,
        status="pending",
        provider=provider_name(),
        error="",
        idempotency_key=key,
        sent_at=None,
        actor_user_id=actor.id,
    )
    db.add(attempt)
    try:
        db.flush()
    except IntegrityError as exc:
        raise AuthFailure(409, "That email attempt was already recorded.") from exc
    # Commit the claim before the provider call so a retry of this key cannot send twice.
    db.commit()
    attempt = db.get(SalesOrderEmail, attempt.id)
    order = _sales(db, workshop_id, order_id, lock=True)
    if attempt is None:
        raise AuthFailure(409, "That email attempt was already recorded.")
    status = "failed"
    error = ""
    sent_at = None
    provider = provider_name()
    try:
        provider = send_mail(recipient=recipient, subject=subject, body=body)
        status = "sent"
        sent_at = datetime.now(UTC)
    except EmailNotConfigured as exc:
        status = "unconfigured"
        error = str(exc)
        provider = "unconfigured"
    except EmailSendFailed as exc:
        status = "failed"
        error = str(exc)
    attempt.status = status
    attempt.provider = provider
    attempt.error = error[:400]
    attempt.sent_at = sent_at
    if status == "sent":
        _record(db, workshop_id, "sales_order.emailed", f"Order confirmation sent for {order.number}", actor_id=actor.id, subject_id=None)
    db.flush()
    return {"order": _sales_payload(db, order), "attempt": _email_payload(attempt), "replayed": False}


def _next_number(db: Session, workshop_id: int, kind: str, prefix: str) -> str:
    year = datetime.now(_ZONE).year
    row = (
        db.query(OrderSequence)
        .filter(OrderSequence.dealer_setup_id == workshop_id, OrderSequence.kind == kind, OrderSequence.year == year)
        .with_for_update()
        .one_or_none()
    )
    if row is None:
        try:
            with db.begin_nested():
                db.add(OrderSequence(dealer_setup_id=workshop_id, kind=kind, year=year, last_number=0))
                db.flush()
        except IntegrityError:
            pass
        row = (
            db.query(OrderSequence)
            .filter(OrderSequence.dealer_setup_id == workshop_id, OrderSequence.kind == kind, OrderSequence.year == year)
            .with_for_update()
            .one()
        )
    row.last_number += 1
    db.flush()
    return f"{prefix}-{year}-{row.last_number:05d}"


def _purchase_lines(db: Session, workshop_id: int, supplier: Supplier, lines) -> list[dict]:
    if not lines:
        raise AuthFailure(422, "Add at least one product.")
    seen: set[int] = set()
    prepared = []
    for line in lines:
        if line.quantity < 1:
            raise AuthFailure(422, "Enter a quantity of at least 1.")
        if line.unit_cost < 0:
            raise AuthFailure(422, "Unit cost cannot be negative.")
        if line.product_id in seen:
            raise AuthFailure(422, "Each product can appear once on a purchase order.")
        seen.add(line.product_id)
        product = db.query(Product).filter(Product.id == line.product_id, Product.dealer_setup_id == workshop_id).one_or_none()
        if product is None:
            raise AuthFailure(404, "That product was not found.")
        brand = db.get(CatalogueBrand, product.brand_id)
        if brand is not None and supplier.brands and brand.code not in supplier.brands:
            raise AuthFailure(422, "This supplier does not sell that brand.")
        prepared.append({"product_id": product.id, "quantity": line.quantity, "unit_cost": money(line.unit_cost)})
    return prepared


def _sales_lines(db: Session, workshop_id: int, lines, discount_percent: Decimal, discount_reason: str) -> tuple[list[dict], dict]:
    if not lines:
        raise AuthFailure(422, "Add at least one product.")
    discount = money(discount_percent or 0)
    if discount < 0 or discount > 100:
        raise AuthFailure(422, "Discount must be between 0 and 100.")
    reason = (discount_reason or "").strip()
    if discount and reason not in DISCOUNT_REASONS:
        raise AuthFailure(422, "Choose a discount reason.")
    if not discount:
        reason = ""
    gst_rows = {row.code: row for row in db.query(GstCategory).filter(GstCategory.dealer_setup_id == workshop_id)}
    seen: set[int] = set()
    prepared = []
    tyre_amount = Decimal("0")
    for line in lines:
        if line.quantity < 1:
            raise AuthFailure(422, "Enter a quantity of at least 1.")
        price = money(line.unit_price)
        if price <= 0:
            raise AuthFailure(422, "Enter the selling price.")
        if line.product_id in seen:
            raise AuthFailure(422, "Each product can appear once on a customer order.")
        seen.add(line.product_id)
        product = db.query(Product).filter(Product.id == line.product_id, Product.dealer_setup_id == workshop_id).one_or_none()
        if product is None:
            raise AuthFailure(404, "That product was not found.")
        gst = gst_rows.get(product.gst_code)
        if gst is None:
            raise AuthFailure(422, "GST is not set for that tyre.")
        amount = money(price * line.quantity)
        tyre_amount += amount
        prepared.append(
            {
                "product_id": product.id,
                "quantity": line.quantity,
                "unit_price": price,
                "gst_rate": money(gst.rate),
                "amount": amount,
            }
        )
    discount_amount = money(tyre_amount * discount / Decimal("100"))
    taxable = money(tyre_amount - discount_amount)
    parts = [(row["gst_rate"], money(row["amount"] * (1 - discount / Decimal("100")))) for row in prepared]
    gst_amount = money(sum((row[2] for row in grouped_gst(parts)), Decimal("0")))
    return prepared, {
        "discount_percent": discount,
        "discount_reason": reason,
        "taxable": taxable,
        "gst": gst_amount,
        "total": money(taxable + gst_amount),
    }


def _customer(
    db: Session,
    workshop_id: int,
    name: str,
    phone: str | None,
    email: str,
    segment: str,
    customer_id: int | None = None,
) -> Customer:
    customer = None
    if customer_id is not None:
        customer = db.get(Customer, customer_id)
        if customer is None or customer.dealer_setup_id != workshop_id:
            raise AuthFailure(404, "Customer not found.")
        if phone and customer.mobile and customer.mobile != phone:
            raise AuthFailure(422, "That mobile does not match the selected customer.")
    elif phone:
        customer = (
            db.query(Customer)
            .filter(Customer.dealer_setup_id == workshop_id, Customer.mobile == phone)
            .one_or_none()
        )
    if customer is None:
        customer = Customer(dealer_setup_id=workshop_id, name=name, mobile=phone, segment=segment, email=email)
        db.add(customer)
        db.flush()
        return customer
    customer.name = name
    if email:
        customer.email = email
    return customer


def _purchase_payload(db: Session, order: PurchaseOrder) -> dict:
    supplier = db.get(Supplier, order.supplier_id)
    lines = db.query(PurchaseOrderLine).filter(PurchaseOrderLine.order_id == order.id).order_by(PurchaseOrderLine.id).all()
    products = {row.id: row for row in db.query(Product).filter(Product.id.in_([line.product_id for line in lines] or [-1]))}
    brands = {row.id: row for row in db.query(CatalogueBrand).filter(CatalogueBrand.dealer_setup_id == order.dealer_setup_id)}
    sizes = {row.id: row for row in db.query(TyreSize).filter(TyreSize.dealer_setup_id == order.dealer_setup_id)}
    invoices = (
        db.query(PurchaseInvoice)
        .filter(PurchaseInvoice.purchase_order_id == order.id)
        .order_by(PurchaseInvoice.id)
        .all()
    )
    payments = (
        db.query(PurchaseOrderPayment)
        .filter(PurchaseOrderPayment.order_id == order.id)
        .order_by(PurchaseOrderPayment.id)
        .all()
    )
    events = db.query(PurchaseOrderEvent).filter(PurchaseOrderEvent.order_id == order.id).order_by(PurchaseOrderEvent.id).all()
    return {
        "id": order.id,
        "number": order.number,
        "supplier_id": order.supplier_id,
        "supplier_name": supplier.name if supplier is not None else "",
        "supplier_gstin": supplier.gstin if supplier is not None else "",
        "supplier_phone": supplier.phone if supplier is not None else "",
        "supplier_email": supplier.email if supplier is not None else "",
        "ordered_at": order.ordered_at.isoformat(),
        "expected_at": order.expected_at.isoformat() if order.expected_at else None,
        "status": order.status,
        "notes": order.notes,
        "total": float(order.total_amount),
        "paid": float(order.paid_amount),
        "outstanding": float(money(order.total_amount - order.paid_amount)),
        "lines": [
            {
                "id": line.id,
                "product_id": line.product_id,
                "brand_name": brands[products[line.product_id].brand_id].name if line.product_id in products else "",
                "size": sizes[products[line.product_id].size_id].label if line.product_id in products else "",
                "pattern": products[line.product_id].pattern if line.product_id in products else "",
                "quantity": line.quantity,
                "received": line.received_quantity,
                "outstanding": line.quantity - line.received_quantity,
                "unit_cost": float(line.unit_cost),
                "amount": float(money(line.unit_cost * line.quantity)),
            }
            for line in lines
        ],
        "invoices": [{"id": row.id, "invoice_number": row.invoice_number} for row in invoices],
        "payments": [
            {"id": row.id, "amount": float(row.amount), "mode": row.mode, "reference": row.reference, "paid_on": row.paid_on.isoformat()}
            for row in payments
        ],
        "history": [
            {
                "from_status": row.from_status,
                "to_status": row.to_status,
                "detail": row.detail,
                "at": row.created_at.isoformat(),
            }
            for row in events
        ],
    }


def _sales_payload(db: Session, order: SalesOrder) -> dict:
    lines = db.query(SalesOrderLine).filter(SalesOrderLine.order_id == order.id).order_by(SalesOrderLine.id).all()
    products = {row.id: row for row in db.query(Product).filter(Product.id.in_([line.product_id for line in lines] or [-1]))}
    brands = {row.id: row for row in db.query(CatalogueBrand).filter(CatalogueBrand.dealer_setup_id == order.dealer_setup_id)}
    sizes = {row.id: row for row in db.query(TyreSize).filter(TyreSize.dealer_setup_id == order.dealer_setup_id)}
    payments = db.query(SalesOrderPayment).filter(SalesOrderPayment.order_id == order.id).order_by(SalesOrderPayment.id).all()
    events = db.query(SalesOrderEvent).filter(SalesOrderEvent.order_id == order.id).order_by(SalesOrderEvent.id).all()
    emails = db.query(SalesOrderEmail).filter(SalesOrderEmail.order_id == order.id).order_by(SalesOrderEmail.id.desc()).all()
    latest = emails[0] if emails else None
    bill = db.get(SalesBill, order.sales_bill_id) if order.sales_bill_id else None
    return {
        "id": order.id,
        "number": order.number,
        "customer_name": order.customer_name,
        "phone": order.phone,
        "email": order.email,
        "company_name": order.company_name,
        "customer_details": order.customer_details,
        "segment": order.segment,
        "ordered_at": order.ordered_at.isoformat(),
        "fulfil_at": order.fulfil_at.isoformat() if order.fulfil_at else None,
        "status": order.status,
        "notes": order.notes,
        "discount_percent": float(order.discount_percent),
        "discount_reason": order.discount_reason,
        "taxable": float(order.taxable_amount),
        "gst": float(order.gst_amount),
        "total": float(order.total_amount),
        "paid": float(order.paid_amount),
        "outstanding": float(money(order.total_amount - order.paid_amount)),
        "sales_bill_id": order.sales_bill_id,
        "bill_number": bill.number if bill is not None else None,
        "email_status": latest.status if latest is not None else "",
        "email_sent_at": latest.sent_at.isoformat() if latest is not None and latest.sent_at else None,
        "email_error": latest.error if latest is not None else "",
        "lines": [
            {
                "id": line.id,
                "product_id": line.product_id,
                "brand_name": brands[products[line.product_id].brand_id].name if line.product_id in products else "",
                "size": sizes[products[line.product_id].size_id].label if line.product_id in products else "",
                "pattern": products[line.product_id].pattern if line.product_id in products else "",
                "quantity": line.quantity,
                "unit_price": float(line.unit_price),
                "gst_rate": float(line.gst_rate),
            }
            for line in lines
        ],
        "payments": [
            {"id": row.id, "amount": float(row.amount), "mode": row.mode, "reference": row.reference, "paid_on": row.paid_on.isoformat()}
            for row in payments
        ],
        "history": [
            {"from_status": row.from_status, "to_status": row.to_status, "detail": row.detail, "at": row.created_at.isoformat()}
            for row in events
        ],
        "emails": [_email_payload(row) for row in emails],
    }


def _email_body(db: Session, order: SalesOrder) -> tuple[str, str]:
    lines = db.query(SalesOrderLine).filter(SalesOrderLine.order_id == order.id).order_by(SalesOrderLine.id).all()
    products = {row.id: row for row in db.query(Product).filter(Product.id.in_([line.product_id for line in lines] or [-1]))}
    sizes = {row.id: row for row in db.query(TyreSize).filter(TyreSize.dealer_setup_id == order.dealer_setup_id)}
    brands = {row.id: row for row in db.query(CatalogueBrand).filter(CatalogueBrand.dealer_setup_id == order.dealer_setup_id)}
    rows = []
    for line in lines:
        product = products.get(line.product_id)
        label = "Tyre"
        if product is not None:
            brand = brands.get(product.brand_id)
            size = sizes.get(product.size_id)
            label = f"{brand.name if brand else ''} {size.label if size else ''} {product.pattern}".strip()
        rows.append(f"- {label} × {line.quantity}")
    fulfil = order.fulfil_at.astimezone(_ZONE).strftime("%d %b %Y %H:%M") if order.fulfil_at else ""
    ordered = order.ordered_at.astimezone(_ZONE).strftime("%d %b %Y %H:%M")
    body = "\n".join(
        [
            f"Hello {order.customer_name},",
            "",
            f"We have received order {order.number}.",
            f"Order date: {ordered}",
            "Products:",
            *rows,
            f"Total: ₹{order.total_amount}",
            f"Amount paid: ₹{order.paid_amount}",
            f"Outstanding: ₹{money(order.total_amount - order.paid_amount)}",
            *( [f"Expected fulfilment: {fulfil}"] if fulfil else [] ),
            "",
            "Black'N'Round",
        ]
    )
    return f"Order {order.number} received", body


def _bill_payment_mode(db: Session, order: SalesOrder, requested: str) -> str:
    payments = (
        db.query(SalesOrderPayment)
        .filter(SalesOrderPayment.order_id == order.id)
        .order_by(SalesOrderPayment.id)
        .all()
    )
    recorded = [normalize_payment_method(row.mode) for row in payments if normalize_payment_method(row.mode) in _PAY_MODES]
    if recorded:
        return recorded[-1]
    requested_mode = normalize_payment_method(requested)
    if requested_mode in _PAY_MODES:
        return requested_mode
    raise AuthFailure(422, PAYMENT_METHOD_HINT)


def _settle_stale_email(attempt: SalesOrderEmail) -> None:
    if attempt.status != "pending":
        return
    created = attempt.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=UTC)
    if datetime.now(UTC) - created <= timedelta(seconds=60):
        return
    attempt.status = "failed"
    attempt.error = "The send was not confirmed."


def _email_payload(row: SalesOrderEmail) -> dict:
    return {
        "id": row.id,
        "status": row.status,
        "recipient": row.recipient,
        "provider": row.provider,
        "error": row.error,
        "sent_at": row.sent_at.isoformat() if row.sent_at else None,
        "created_at": row.created_at.isoformat(),
    }


def _products(db: Session, workshop_id: int) -> list[dict]:
    brands = {row.id: row for row in db.query(CatalogueBrand).filter(CatalogueBrand.dealer_setup_id == workshop_id)}
    sizes = {row.id: row for row in db.query(TyreSize).filter(TyreSize.dealer_setup_id == workshop_id)}
    stock = {
        int(product_id): int(quantity)
        for product_id, quantity in (
            db.query(StockLot.product_id, func.coalesce(func.sum(StockLot.quantity_unsold), 0))
            .filter(StockLot.dealer_setup_id == workshop_id)
            .group_by(StockLot.product_id)
            .all()
        )
    }
    items = []
    for product in db.query(Product).filter(Product.dealer_setup_id == workshop_id).all():
        brand = brands.get(product.brand_id)
        size = sizes.get(product.size_id)
        items.append(
            {
                "id": product.id,
                "brand_code": brand.code if brand else "",
                "brand_name": brand.name if brand else "",
                "size": size.label if size else "",
                "pattern": product.pattern,
                "invoice": float(product.invoice_price) if product.invoice_price is not None else None,
                "selling": float(product.selling_price) if product.selling_price is not None else None,
                "stock": stock.get(product.id, 0),
            }
        )
    items.sort(key=lambda row: (row["brand_name"], row["size"], row["pattern"]))
    return items


def _purchase_orders(db: Session, workshop_id: int) -> list[PurchaseOrder]:
    return (
        db.query(PurchaseOrder)
        .filter(PurchaseOrder.dealer_setup_id == workshop_id)
        .order_by(PurchaseOrder.id.desc())
        .all()
    )


def _sales_orders(db: Session, workshop_id: int) -> list[SalesOrder]:
    return db.query(SalesOrder).filter(SalesOrder.dealer_setup_id == workshop_id).order_by(SalesOrder.id.desc()).all()


def _purchase(db: Session, workshop_id: int, order_id: int, *, lock: bool) -> PurchaseOrder:
    query = db.query(PurchaseOrder).filter(PurchaseOrder.id == order_id, PurchaseOrder.dealer_setup_id == workshop_id)
    if lock:
        query = query.with_for_update()
    order = query.one_or_none()
    if order is None:
        raise AuthFailure(404, "That purchase order was not found.")
    return order


def _sales(db: Session, workshop_id: int, order_id: int, *, lock: bool) -> SalesOrder:
    query = db.query(SalesOrder).filter(SalesOrder.id == order_id, SalesOrder.dealer_setup_id == workshop_id)
    if lock:
        query = query.with_for_update()
    order = query.one_or_none()
    if order is None:
        raise AuthFailure(404, "That customer order was not found.")
    return order


def _purchase_by_key(db: Session, workshop_id: int, key: str) -> PurchaseOrder | None:
    return (
        db.query(PurchaseOrder)
        .filter(PurchaseOrder.dealer_setup_id == workshop_id, PurchaseOrder.idempotency_key == key)
        .one_or_none()
    )


def _supplier(db: Session, workshop_id: int, supplier_id: int) -> Supplier:
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id, Supplier.dealer_setup_id == workshop_id).one_or_none()
    if supplier is None:
        raise AuthFailure(404, "That supplier was not found.")
    return supplier


def _purchase_event(db: Session, order: PurchaseOrder, previous: str, target: str, detail: str, actor_id: int) -> None:
    db.add(
        PurchaseOrderEvent(
            order_id=order.id,
            from_status=previous,
            to_status=target,
            detail=detail[:240],
            actor_user_id=actor_id,
        )
    )


def _sales_event(db: Session, order: SalesOrder, previous: str, target: str, detail: str, actor_id: int) -> None:
    db.add(
        SalesOrderEvent(
            order_id=order.id,
            from_status=previous,
            to_status=target,
            detail=detail[:240],
            actor_user_id=actor_id,
        )
    )


def _key(value: str) -> str:
    key = value.strip()
    if not key:
        raise AuthFailure(422, "This save needs a submission key.")
    return key


def _phone(value: str) -> str:
    digits = "".join(character for character in value if character.isdigit())
    if len(digits) != 10 or digits[0] not in "6789":
        raise AuthFailure(422, "Enter a 10-digit mobile number.")
    return digits


def _optional_phone(value: str | None) -> str | None:
    if value is None or not str(value).strip():
        return None
    return _phone(value)
