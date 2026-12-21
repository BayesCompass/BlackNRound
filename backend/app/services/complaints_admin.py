"""Complaint register and complaints per 100 tyres sold."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth.errors import AuthFailure
from app.models.access import User
from app.models.billing import (
    COMPLAINT_REASONS,
    COMPLAINT_STATUSES,
    Complaint,
    ComplaintEvent,
    Customer,
    SalesBill,
    SalesBillLine,
)
from app.models.products import CatalogueBrand, TyreSize
from app.schemas.billing import ComplaintCreate, ComplaintUpdate
from app.services.auth import _record, _workshop_id
from app.services.products_admin import ensure_catalogue
from app.utils.dates import workshop_today


def _phone(value: str | None) -> str:
    digits = "".join(character for character in (value or "") if character.isdigit())
    if len(digits) != 10 or digits[0] not in "6789":
        raise AuthFailure(422, "Enter a 10-digit mobile number.")
    return digits


def _optional_phone(value: str | None) -> str | None:
    if value is None or not str(value).strip():
        return None
    return _phone(value)


def _window() -> tuple:
    today = workshop_today()
    start = today - timedelta(days=365)
    return start, today


def read_board(db: Session, actor: User) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    ensure_catalogue(db, workshop_id)
    db.commit()
    start, today = _window()
    brands = (
        db.query(CatalogueBrand)
        .filter(CatalogueBrand.dealer_setup_id == workshop_id)
        .order_by(CatalogueBrand.id)
        .all()
    )
    sizes = [
        row.label
        for row in db.query(TyreSize).filter(TyreSize.dealer_setup_id == workshop_id).order_by(TyreSize.label)
    ]
    complaints = (
        db.query(Complaint)
        .filter(
            Complaint.dealer_setup_id == workshop_id,
            Complaint.complained_on >= start,
            Complaint.complained_on <= today,
        )
        .order_by(Complaint.complained_on.desc(), Complaint.id.desc())
        .all()
    )
    sold_rows = (
        db.query(SalesBillLine.brand_code, func.coalesce(func.sum(SalesBillLine.quantity), 0))
        .join(SalesBill, SalesBill.id == SalesBillLine.bill_id)
        .filter(
            SalesBill.dealer_setup_id == workshop_id,
            SalesBill.bill_date >= start,
            SalesBill.bill_date <= today,
        )
        .group_by(SalesBillLine.brand_code)
        .all()
    )
    sold = {code: int(quantity) for code, quantity in sold_rows}
    sales_recorded = sum(sold.values()) > 0
    complaint_counts: dict[str, int] = {}
    for row in complaints:
        complaint_counts[row.brand_code] = complaint_counts.get(row.brand_code, 0) + 1
    rates = []
    for brand in brands:
        units = sold.get(brand.code, 0)
        count = complaint_counts.get(brand.code, 0)
        rates.append(
            {
                "brand_code": brand.code,
                "brand_name": brand.name,
                "complaints": count,
                "tyres_sold": units,
                "per_100": None if units == 0 else round(count / units * 100, 2),
            }
        )
    rates.sort(key=lambda item: (item["per_100"] is None, -(item["per_100"] or 0), item["brand_name"]))
    open_count = sum(1 for row in complaints if row.status == "Open")
    sent = sum(1 for row in complaints if row.status == "Sent to brand")
    resolved = sum(1 for row in complaints if row.status == "Resolved")
    shown = complaints[:40]
    bill_ids = [row.sales_bill_id for row in shown if row.sales_bill_id is not None]
    line_ids = [row.sales_bill_line_id for row in shown if row.sales_bill_line_id is not None]
    bills = {
        bill.id: bill
        for bill in (
            db.query(SalesBill)
            .filter(SalesBill.id.in_(bill_ids), SalesBill.dealer_setup_id == workshop_id)
            .all()
            if bill_ids
            else []
        )
    }
    lines = {
        line.id: line
        for line in (db.query(SalesBillLine).filter(SalesBillLine.id.in_(line_ids)).all() if line_ids else [])
    }
    return {
        "open": open_count,
        "sent_to_brand": sent,
        "resolved": resolved,
        "sales_recorded": sales_recorded,
        "brands": [{"code": row.code, "name": row.name} for row in brands],
        "sizes": sizes,
        "rates": rates,
        "items": [_item(row, bills.get(row.sales_bill_id), lines.get(row.sales_bill_line_id)) for row in shown],
        "total": len(complaints),
    }


def _item(row: Complaint, bill: SalesBill | None = None, line: SalesBillLine | None = None) -> dict:
    linked_line = line if bill is not None and line is not None and line.bill_id == bill.id else None
    return {
        "id": row.id,
        "date": row.complained_on.isoformat(),
        "customer": row.customer_name,
        "phone": row.phone,
        "vehicle": row.vehicle_no,
        "brand_code": row.brand_code,
        "size": row.size,
        "pattern": linked_line.pattern if linked_line is not None else None,
        "sales_bill_id": row.sales_bill_id,
        "sales_bill_line_id": row.sales_bill_line_id,
        "invoice_number": bill.number if bill is not None else None,
        "reason": row.reason,
        "note": row.note,
        "status": row.status,
        "resolution": row.resolution,
        "resolved_on": row.resolved_on.isoformat() if row.resolved_on else None,
    }


def create_complaint(db: Session, actor: User, payload: ComplaintCreate) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    ensure_catalogue(db, workshop_id)
    phone = _optional_phone(payload.phone)
    reason = payload.reason or ""
    if reason not in COMPLAINT_REASONS:
        raise AuthFailure(422, "Choose a complaint reason.")
    customer = None
    if payload.customer_id is not None:
        customer = db.get(Customer, payload.customer_id)
        if customer is None or customer.dealer_setup_id != workshop_id:
            raise AuthFailure(404, "Customer not found.")
        if phone and customer.mobile and customer.mobile != phone:
            raise AuthFailure(422, "That mobile does not match the selected customer.")
        if phone is None:
            phone = customer.mobile
    elif phone:
        customer = (
            db.query(Customer)
            .filter(Customer.dealer_setup_id == workshop_id, Customer.mobile == phone)
            .one_or_none()
        )
        if customer is None:
            raise AuthFailure(404, "Customer not found.")
    else:
        raise AuthFailure(422, "Find the customer before saving a complaint.")
    if payload.sales_bill_id is None or payload.sales_bill_line_id is None:
        raise AuthFailure(422, "Select the invoice and the tyre that was sold.")
    bill = db.get(SalesBill, payload.sales_bill_id)
    if bill is None or bill.dealer_setup_id != workshop_id:
        raise AuthFailure(404, "Invoice not found.")
    if bill.customer_id != customer.id:
        raise AuthFailure(422, "That invoice does not belong to this customer.")
    line = db.get(SalesBillLine, payload.sales_bill_line_id)
    if line is None or line.bill_id != bill.id:
        raise AuthFailure(422, "That tyre is not on the selected invoice.")
    if bill.service_only or not line.brand_code or not line.size or not line.pattern or line.quantity < 1:
        raise AuthFailure(422, "That invoice has no tyre purchase.")
    # Brand, pattern, and size come from the stored bill line. Client values are ignored.
    brand_code = line.brand_code
    size = line.size
    vehicle_no = bill.vehicle_no or ""
    name = customer.name
    note = (payload.note or "").strip()[:240]
    row = Complaint(
        dealer_setup_id=workshop_id,
        customer_id=customer.id,
        complained_on=workshop_today(),
        customer_name=name,
        phone=phone,
        vehicle_no=vehicle_no,
        brand_code=brand_code,
        size=size,
        sales_bill_id=bill.id,
        sales_bill_line_id=line.id,
        reason=reason,
        note=note,
        status="Open",
        actor_user_id=actor.id,
    )
    db.add(row)
    db.flush()
    db.add(ComplaintEvent(complaint_id=row.id, status="Open", actor_user_id=actor.id))
    _record(
        db,
        workshop_id,
        "complaint.created",
        f"{brand_code} {line.pattern} {size} on {bill.number}",
        actor_id=actor.id,
        subject_id=None,
    )
    db.commit()
    return read_board(db, actor)


def update_complaint(db: Session, actor: User, complaint_id: int, payload: ComplaintUpdate) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    row = db.get(Complaint, complaint_id)
    if row is None or row.dealer_setup_id != workshop_id:
        raise AuthFailure(404, "Complaint not found.")
    status = payload.status or ""
    if status not in COMPLAINT_STATUSES:
        raise AuthFailure(422, "Choose Open, Sent to brand, or Resolved.")
    resolution = (payload.resolution or "").strip()
    if status == "Resolved" and not resolution and not row.resolution:
        raise AuthFailure(422, "Enter how the complaint was resolved.")
    row.status = status
    if resolution:
        row.resolution = resolution[:500]
    row.resolved_on = workshop_today() if status == "Resolved" else None
    row.updated_at = datetime.now(UTC)
    db.add(
        ComplaintEvent(
            complaint_id=row.id,
            status=status,
            resolution=row.resolution,
            actor_user_id=actor.id,
        )
    )
    _record(db, workshop_id, "complaint.updated", status, actor_id=actor.id, subject_id=None)
    db.commit()
    return read_board(db, actor)
