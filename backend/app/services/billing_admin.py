"""New bills, bill history, customer lookup, and lost-sale handoff."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.commercial import assert_discount
from app.auth.errors import AuthFailure
from app.auth.locations import visible_location_ids
from app.auth.permissions import DEFAULT_DISCOUNTS, capabilities_for
from app.models.access import DiscountLimits, Location, User
from app.models.billing import (
    BILL_PAYMENTS,
    DISCOUNT_REASONS,
    LOST_SALE_REASONS,
    SEGMENTS,
    Customer,
    CustomerPayment,
    LostSale,
    SalesBill,
    SalesBillLine,
    SalesBillService,
    Vehicle,
)
from app.models.inventory import StockLot
from app.models.products import CatalogueBrand, FreeServiceRule, GstCategory, Product, ServicePrice, TyreSize
from app.models.settings import BusinessProfile
from app.schemas.billing import BillCreate, LostSaleCreate
from app.schemas.crm import EnquiryCreate
from app.services.auth import _record, _workshop_id
from app.services.payment_methods import PAYMENT_METHOD_HINT, normalize_payment_method
from app.services.crm import CrmError, EnquiryService
from app.services.inventory import is_interstate, money, sell_lots
from app.services.products_admin import apply_due_prices, ensure_catalogue
from app.utils.dates import workshop_today

_GSTIN = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_BILL_SERVICES = ("Alignment", "Balancing", "Rotation", "Puncture", "Nitrogen", "Valve", "Alloy repair")
_PER_WHEEL = {"Balancing", "Valve"}


def _phone(value: str | None) -> str:
    digits = "".join(character for character in (value or "") if character.isdigit())
    if len(digits) != 10 or digits[0] not in "6789":
        raise AuthFailure(422, "Enter a 10-digit mobile number.")
    return digits


def _optional_phone(value: str | None) -> str | None:
    if value is None or not str(value).strip():
        return None
    return _phone(value)


def _price_or_none(value: Decimal | float | int | None) -> float | None:
    if value is None:
        return None
    return float(value)


def _text(value: str | None, limit: int) -> str:
    return (value or "").strip()[:limit]


def _reg_key(value: str) -> str:
    return re.sub(r"\s+", "", value).upper()


def _cap(db: Session, actor: User) -> Decimal:
    limits = db.query(DiscountLimits).filter(DiscountLimits.dealer_setup_id == actor.dealer_setup_id).one_or_none()
    if limits is None:
        return DEFAULT_DISCOUNTS[f"{actor.role}_percent"]
    return getattr(limits, f"{actor.role}_percent")


def _check_discount(db: Session, actor: User, percent: Decimal) -> None:
    limits = db.query(DiscountLimits).filter(DiscountLimits.dealer_setup_id == actor.dealer_setup_id).one_or_none()
    if limits is None:
        cap = DEFAULT_DISCOUNTS[f"{actor.role}_percent"]
        if percent < 0 or percent > cap:
            raise AuthFailure(403, "That discount is above your limit.")
        return
    assert_discount(db, actor, percent)


def _profile(db: Session, workshop_id: int) -> BusinessProfile | None:
    return db.query(BusinessProfile).filter(BusinessProfile.dealer_setup_id == workshop_id).one_or_none()


def _prefix(today: date) -> str:
    start = today.year if today.month >= 4 else today.year - 1
    return f"INV/{str(start)[2:]}-{str(start + 1)[2:]}/"


def _next_number(db: Session, workshop_id: int, today: date) -> tuple[str, str]:
    profile = _profile(db, workshop_id)
    if profile is None:
        count = db.query(func.count(SalesBill.id)).filter(SalesBill.dealer_setup_id == workshop_id).scalar() or 0
        profile = BusinessProfile(
            dealer_setup_id=workshop_id,
            bill_prefix=_prefix(today),
            next_bill_number=int(count) + 1,
        )
        db.add(profile)
        db.flush()
    prefix = profile.bill_prefix or _prefix(today)
    number = profile.next_bill_number or 1
    while True:
        label = f"{prefix}{number:04d}"
        if len(label) > 40:
            raise AuthFailure(422, "The bill number is too long. Shorten the prefix.")
        taken = (
            db.query(SalesBill.id)
            .filter(SalesBill.dealer_setup_id == workshop_id, SalesBill.number == label)
            .first()
        )
        if taken is None:
            profile.next_bill_number = number + 1
            profile.updated_at = datetime.now(UTC)
            return label, profile.bill_footer or ""
        number += 1


def _visible_stock(db: Session, actor: User) -> dict[int, int]:
    location_ids = visible_location_ids(db, actor)
    if not location_ids:
        return {}
    rows = (
        db.query(StockLot.product_id, func.coalesce(func.sum(StockLot.quantity_unsold), 0))
        .filter(StockLot.dealer_setup_id == actor.dealer_setup_id, StockLot.location_id.in_(location_ids))
        .group_by(StockLot.product_id)
        .all()
    )
    return {int(product_id): int(quantity) for product_id, quantity in rows}


def read_board(db: Session, actor: User) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    ensure_catalogue(db, workshop_id)
    apply_due_prices(db, workshop_id)
    db.commit()
    caps = capabilities_for(actor.role)
    stock = _visible_stock(db, actor)
    brands = {
        row.id: row
        for row in db.query(CatalogueBrand).filter(CatalogueBrand.dealer_setup_id == workshop_id).all()
    }
    sizes = {row.id: row for row in db.query(TyreSize).filter(TyreSize.dealer_setup_id == workshop_id).all()}
    gst = {row.code: row for row in db.query(GstCategory).filter(GstCategory.dealer_setup_id == workshop_id).all()}
    products = []
    for product in db.query(Product).filter(Product.dealer_setup_id == workshop_id).order_by(Product.id).all():
        brand = brands[product.brand_id]
        size = sizes[product.size_id]
        rate = gst[product.gst_code]
        item = {
            "id": product.id,
            "brand_code": brand.code,
            "brand_name": brand.name,
            "color": brand.color,
            "size": size.label,
            "pattern": product.pattern,
            "load_index": product.load_index,
            "speed_rating": product.speed_rating,
            "selling": _price_or_none(product.selling_price),
            "rsp": _price_or_none(product.rsp_price),
            "stock": stock.get(product.id, 0),
            "gst_rate": float(rate.rate),
            "hsn": product.hsn or rate.hsn,
            "warranty_years": brand.warranty_years,
            "sku": product.sku,
        }
        if caps["see_cost"]:
            item["invoice"] = _price_or_none(product.invoice_price)
        products.append(item)
    services = [
        {
            "name": row.name,
            "unit": row.unit,
            "by_class": row.by_class,
            "flat_price": float(row.flat_price),
            "hatch": float(row.hatch),
            "sedan": float(row.sedan),
            "muv": float(row.muv),
            "suv": float(row.suv),
        }
        for row in db.query(ServicePrice).filter(ServicePrice.dealer_setup_id == workshop_id).order_by(ServicePrice.id)
        if row.name in _BILL_SERVICES
    ]
    rule = db.query(FreeServiceRule).filter(FreeServiceRule.dealer_setup_id == workshop_id).one()
    profile = _profile(db, workshop_id)
    home = (profile.gstin if profile else "")[:2]
    return {
        "discount_cap": f"{_cap(db, actor):.2f}",
        "see_cost": bool(caps["see_cost"]),
        "see_margin": bool(caps["see_margin"]),
        "home_state": home if home.isdigit() else "",
        "sizes": sorted({item["size"] for item in products}),
        "brands": [
            {"code": row.code, "name": row.name, "color": row.color}
            for row in db.query(CatalogueBrand).filter(CatalogueBrand.dealer_setup_id == workshop_id).order_by(CatalogueBrand.id)
        ],
        "products": products,
        "services": services,
        "free_rule": {
            "min_tyres": rule.min_tyres,
            "follow_up_days": rule.follow_up_days,
            "services": list(rule.services),
        },
        "bill_services": list(_BILL_SERVICES),
    }


def lookup_customer(db: Session, actor: User, phone: str) -> dict:
    mobile = _phone(phone)
    customer = (
        db.query(Customer)
        .filter(Customer.dealer_setup_id == actor.dealer_setup_id, Customer.mobile == mobile)
        .one_or_none()
    )
    if customer is None:
        raise AuthFailure(404, "New customer. Details save with the bill.")
    return _customer_payload(db, customer)


_PG_INTEGER_MAX = 2_147_483_647


def _customer_id_from_query(needle: str) -> int | None:
    """Convert a query to a customer id only when it is a safe integer.

    Mobile numbers stay strings. A 10-digit mobile can exceed the PostgreSQL
    integer range, so it must not be compared with customers.id.
    """
    if not needle.isdigit() or needle.startswith("0") or len(needle) > 10:
        return None
    if len(needle) == 10 and needle > str(_PG_INTEGER_MAX):
        return None
    value = int(needle)
    if value < 1 or value > _PG_INTEGER_MAX:
        return None
    return value


def _search_item(row: Customer) -> dict:
    return {
        "id": row.id,
        "name": row.name,
        "mobile": row.mobile,
        "segment": row.segment,
        "source_customer_id": row.source_customer_id,
        "needs_review": bool(row.needs_review),
    }


def search_customers(db: Session, actor: User, query: str) -> dict:
    needle = (query or "").strip()
    if not needle:
        raise AuthFailure(422, "Enter a customer name, ID, source ID, mobile, or vehicle.")
    if not needle.isdigit() and len(needle) < 2:
        raise AuthFailure(422, "Enter at least 2 characters to search customers.")
    pattern = f"%{needle}%"
    vehicle_ids = [
        row.customer_id
        for row in db.query(Vehicle.customer_id)
        .join(Customer, Customer.id == Vehicle.customer_id)
        .filter(
            Customer.dealer_setup_id == actor.dealer_setup_id,
            (Vehicle.vehicle_no.ilike(pattern)) | (Vehicle.reg_key.ilike(pattern.replace(" ", ""))),
        )
        .all()
    ]
    customer_id = _customer_id_from_query(needle)
    exact_filters = [
        func.lower(Customer.source_customer_id) == needle.lower(),
        Customer.mobile == needle,
    ]
    if customer_id is not None:
        exact_filters.append(Customer.id == customer_id)
    exact_match = exact_filters[0]
    for item in exact_filters[1:]:
        exact_match = exact_match | item
    exact_rows = (
        db.query(Customer)
        .filter(Customer.dealer_setup_id == actor.dealer_setup_id, exact_match)
        .all()
    )

    def exact_rank(row: Customer) -> tuple[int, int]:
        if customer_id is not None and row.id == customer_id:
            return (0, row.id)
        if row.source_customer_id and row.source_customer_id.lower() == needle.lower():
            return (1, row.id)
        return (2, row.id)

    exact_rows.sort(key=exact_rank)
    exact_ids = [row.id for row in exact_rows]

    filters = [
        Customer.name.ilike(pattern),
        Customer.mobile.ilike(pattern),
        Customer.source_customer_id.ilike(pattern),
    ]
    if customer_id is not None:
        filters.append(Customer.id == customer_id)
    if vehicle_ids:
        filters.append(Customer.id.in_(vehicle_ids))
    match = filters[0]
    for item in filters[1:]:
        match = match | item
    partial_query = db.query(Customer).filter(Customer.dealer_setup_id == actor.dealer_setup_id, match)
    if exact_ids:
        partial_query = partial_query.filter(Customer.id.notin_(exact_ids))
    remaining = max(0, 20 - len(exact_rows))
    partial_rows = partial_query.order_by(Customer.name, Customer.id).limit(remaining).all() if remaining else []
    rows = [*exact_rows, *partial_rows][:20]
    return {"items": [_search_item(row) for row in rows]}


def read_customer(db: Session, actor: User, customer_id: int) -> dict:
    customer = db.get(Customer, customer_id)
    if customer is None or customer.dealer_setup_id != actor.dealer_setup_id:
        raise AuthFailure(404, "Customer not found.")
    return _customer_payload(db, customer)


def lookup_vehicle(db: Session, actor: User, vehicle_no: str) -> dict:
    key = _reg_key(vehicle_no)
    if not key:
        raise AuthFailure(404, "Vehicle not found.")
    vehicle = (
        db.query(Vehicle)
        .join(Customer, Customer.id == Vehicle.customer_id)
        .filter(Customer.dealer_setup_id == actor.dealer_setup_id, Vehicle.reg_key == key)
        .one_or_none()
    )
    if vehicle is None:
        raise AuthFailure(404, "Vehicle not found.")
    customer = db.get(Customer, vehicle.customer_id)
    assert customer is not None
    payload = _customer_payload(db, customer)
    payload["vehicle_no"] = vehicle.vehicle_no
    payload["model"] = vehicle.model
    payload["size"] = vehicle.size
    return payload


def _customer_payload(db: Session, customer: Customer) -> dict:
    vehicles = db.query(Vehicle).filter(Vehicle.customer_id == customer.id).order_by(Vehicle.id).all()
    bills = (
        db.query(SalesBill)
        .filter(SalesBill.customer_id == customer.id)
        .order_by(SalesBill.bill_date.desc(), SalesBill.id.desc())
        .all()
    )
    last = bills[0] if bills else None
    last_lines = []
    if last is not None:
        last_lines = [
            {"quantity": line.quantity, "brand_name": line.brand_name, "size": line.size}
            for line in db.query(SalesBillLine).filter(SalesBillLine.bill_id == last.id).all()
        ]
    service_visits = (
        db.query(func.count(SalesBillService.id))
        .join(SalesBill, SalesBill.id == SalesBillService.bill_id)
        .filter(SalesBill.customer_id == customer.id)
        .scalar()
        or 0
    )
    free_rows = (
        db.query(SalesBillService)
        .join(SalesBill, SalesBill.id == SalesBillService.bill_id)
        .filter(SalesBill.customer_id == customer.id, SalesBillService.free.is_(True))
        .all()
    )
    from app.models.billing import Complaint

    complaints = (
        db.query(Complaint)
        .filter(Complaint.customer_id == customer.id)
        .order_by(Complaint.id.desc())
        .all()
    )
    return {
        "id": customer.id,
        "name": customer.name,
        "mobile": customer.mobile,
        "segment": customer.segment,
        "source_customer_id": customer.source_customer_id,
        "needs_review": bool(customer.needs_review),
        "gstin": customer.gstin,
        "email": customer.email,
        "vehicles": [
            {
                "vehicle_no": row.vehicle_no,
                "model": row.model,
                "size": row.size,
                "odometer": row.odometer,
                "needs_review": bool(row.needs_review),
            }
            for row in vehicles
        ],
        "last_bill": None
        if last is None
        else {
            "date": last.bill_date.isoformat(),
            "number": last.number,
            "tyre_amount": float(last.tyre_amount),
            "lines": last_lines,
        },
        "service_visits": int(service_visits),
        "free_services": len(free_rows),
        "free_service_value": float(money(sum((row.rate for row in free_rows), Decimal("0")))),
        "complaints": len(complaints),
        "complaint_reason": complaints[0].reason if complaints else None,
        "complaint_brand": complaints[0].brand_code if complaints else None,
        "wants": last.wants if last is not None else "",
        "usage": last.usage if last is not None else "",
    }


def _service_rate(row: ServicePrice, vehicle_class: str) -> Decimal:
    if row.by_class:
        return money(getattr(row, vehicle_class, row.sedan) or row.sedan)
    return money(row.flat_price)


def _follow_up_free(db: Session, customer_id: int, name: str, rule: FreeServiceRule, today: date) -> bool:
    if name not in rule.services:
        return False
    bills = (
        db.query(SalesBill)
        .filter(SalesBill.customer_id == customer_id, SalesBill.tyre_count >= rule.min_tyres)
        .order_by(SalesBill.bill_date.desc(), SalesBill.id.desc())
        .all()
    )
    if not bills:
        return False
    source = bills[0]
    if today > source.bill_date + timedelta(days=rule.follow_up_days):
        return False
    used = (
        db.query(SalesBillService.id)
        .join(SalesBill, SalesBill.id == SalesBillService.bill_id)
        .filter(
            SalesBill.customer_id == customer_id,
            SalesBill.bill_date > source.bill_date,
            SalesBillService.name == name,
            SalesBillService.free.is_(True),
            SalesBillService.free_reason == "With 4 tyres",
        )
        .first()
    )
    return used is None


def _invoice(db: Session, bill: SalesBill) -> dict:
    lines = db.query(SalesBillLine).filter(SalesBillLine.bill_id == bill.id).order_by(SalesBillLine.id).all()
    services = db.query(SalesBillService).filter(SalesBillService.bill_id == bill.id).order_by(SalesBillService.id).all()
    profile = _profile(db, bill.dealer_setup_id)
    parts: dict[Decimal, Decimal] = {}
    tyre_total = money(bill.tyre_amount)
    for line in lines:
        share = (money(line.amount) / tyre_total) if tyre_total else Decimal("0")
        taxable = money((money(line.amount) - money(bill.offer_amount) * share) * (1 - bill.discount_percent / Decimal("100")))
        parts[line.gst_rate] = parts.get(line.gst_rate, Decimal("0")) + taxable
    service_rate = services[0].gst_rate if services else Decimal("18")
    if bill.service_amount:
        parts[service_rate] = parts.get(service_rate, Decimal("0")) + money(
            bill.service_amount * (1 - bill.discount_percent / Decimal("100"))
        )
    tax = []
    for rate in sorted(parts, reverse=True):
        taxable = money(parts[rate])
        if taxable == 0:
            continue
        gst = money(taxable * rate / Decimal("100"))
        half = money(gst / 2)
        tax.append(
            {
                "rate": float(rate),
                "taxable": float(taxable),
                "gst": float(gst),
                "igst": float(gst) if bill.interstate else 0,
                "cgst": 0 if bill.interstate else float(half),
                "sgst": 0 if bill.interstate else float(money(gst - half)),
            }
        )
    return {
        "id": bill.id,
        "number": bill.number,
        "date": bill.bill_date.isoformat(),
        "customer": bill.customer_name,
        "phone": bill.phone,
        "vehicle": bill.vehicle_no,
        "model": bill.model,
        "customer_gstin": bill.customer_gstin,
        "email": bill.email,
        "email_sent": False,
        "payment_mode": bill.payment_mode,
        "paid_amount": float(bill.paid_amount),
        "interstate": bill.interstate,
        "service_only": bill.service_only,
        "tally": bill.tally_status,
        "footer_note": bill.footer_note,
        "list_amount": float(bill.list_amount),
        "tyre_amount": float(bill.tyre_amount),
        "offer_amount": float(bill.offer_amount),
        "discount_percent": float(bill.discount_percent),
        "discount_reason": bill.discount_reason,
        "discount_amount": float(bill.discount_amount),
        "service_amount": float(bill.service_amount),
        "free_service_value": float(bill.free_service_value),
        "taxable": float(bill.taxable_amount),
        "gst": float(bill.gst_amount),
        "total": float(bill.total_amount),
        "tax": tax,
        "lines": [
            {
                "description": f"{line.brand_name} {line.pattern} {line.size}",
                "brand_name": line.brand_name,
                "pattern": line.pattern,
                "size": line.size,
                "quantity": line.quantity,
                "list_price": float(line.list_price),
                "price": float(line.price),
                "amount": float(line.amount),
                "gst_rate": float(line.gst_rate),
                "hsn": line.hsn,
            }
            for line in lines
        ],
        "services": [
            {
                "name": row.name,
                "quantity": row.quantity,
                "rate": float(row.rate),
                "amount": float(row.amount),
                "free": row.free,
                "free_reason": row.free_reason,
                "gst_rate": float(row.gst_rate),
                "hsn": row.hsn,
            }
            for row in services
        ],
        "dealer": {
            "trade_name": profile.trade_name if profile else "",
            "legal_name": profile.legal_name if profile else "",
            "gstin": profile.gstin if profile else "",
            "phone": profile.phone if profile else "",
            "address": profile.address if profile else "",
            "logo": profile.logo if profile else None,
        },
    }


def create_bill(db: Session, actor: User, payload: BillCreate) -> tuple[dict, bool]:
    workshop_id = _workshop_id(db, lock=True)
    ensure_catalogue(db, workshop_id)
    apply_due_prices(db, workshop_id)
    key = payload.idempotency_key.strip()
    existing = (
        db.query(SalesBill)
        .filter(SalesBill.dealer_setup_id == workshop_id, SalesBill.idempotency_key == key)
        .one_or_none()
    )
    if existing is not None:
        return _invoice(db, existing), False

    phone = _optional_phone(payload.phone)
    entered_name = _text(payload.name, 120)
    segment = payload.segment if payload.segment in SEGMENTS else "Private"
    payment_mode = normalize_payment_method(payload.payment_mode)
    if payment_mode not in BILL_PAYMENTS:
        raise AuthFailure(422, PAYMENT_METHOD_HINT)
    gstin = (payload.customer_gstin or "").strip().upper().replace(" ", "")
    if gstin and not _GSTIN.fullmatch(gstin):
        raise AuthFailure(422, "Enter a 15-character GSTIN.")
    email = _text(payload.email, 160)
    if email and not _EMAIL.fullmatch(email):
        raise AuthFailure(422, "Enter the customer’s email.")
    if not payload.lines and not payload.services:
        raise AuthFailure(422, "Add a tyre or pick a service.")

    today = workshop_today()
    gst_rows = {row.code: row for row in db.query(GstCategory).filter(GstCategory.dealer_setup_id == workshop_id)}
    brands = {row.id: row for row in db.query(CatalogueBrand).filter(CatalogueBrand.dealer_setup_id == workshop_id)}
    sizes = {row.id: row for row in db.query(TyreSize).filter(TyreSize.dealer_setup_id == workshop_id)}
    location_ids = visible_location_ids(db, actor)

    prepared_lines = []
    tyre_count = 0
    list_amount = Decimal("0")
    tyre_amount = Decimal("0")
    bridgestone = False
    for line in payload.lines:
        if line.quantity < 1:
            raise AuthFailure(422, "Enter a quantity of at least 1.")
        product = db.get(Product, line.product_id)
        if product is None or product.dealer_setup_id != workshop_id:
            raise AuthFailure(404, "That tyre is not in the catalogue.")
        price = money(line.price)
        if price <= 0:
            raise AuthFailure(422, "Enter the price charged.")
        if product.selling_price is None or product.selling_price <= 0:
            raise AuthFailure(422, "Set a selling price in Price lists before billing this tyre.")
        list_price = money(product.selling_price)
        if list_price > 0 and price < list_price:
            cut = money((list_price - price) * Decimal("100") / list_price)
            _check_discount(db, actor, cut)
        available = (
            db.query(func.coalesce(func.sum(StockLot.quantity_unsold), 0))
            .filter(
                StockLot.product_id == product.id,
                StockLot.location_id.in_(location_ids or [-1]),
            )
            .scalar()
        )
        already = sum(item["quantity"] for item in prepared_lines if item["product"].id == product.id)
        if int(available or 0) < already + line.quantity:
            raise AuthFailure(422, "Not enough stock for this bill.")
        brand = brands[product.brand_id]
        size = sizes[product.size_id]
        rate = gst_rows[product.gst_code]
        amount = money(price * line.quantity)
        prepared_lines.append(
            {
                "product": product,
                "brand": brand,
                "size": size,
                "rate": rate,
                "quantity": line.quantity,
                "price": price,
                "list_price": list_price,
                "amount": amount,
            }
        )
        tyre_count += line.quantity
        list_amount += money(list_price * line.quantity)
        tyre_amount += amount
        if brand.code == "BS":
            bridgestone = True

    rule = db.query(FreeServiceRule).filter(FreeServiceRule.dealer_setup_id == workshop_id).one()
    prices = {
        row.name: row
        for row in db.query(ServicePrice).filter(ServicePrice.dealer_setup_id == workshop_id)
    }
    service_gst = gst_rows.get("svc")
    if service_gst is None:
        raise AuthFailure(422, "Service GST is not set.")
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
    else:
        raise AuthFailure(422, "Enter a 10-digit mobile number.")
    if customer is not None and not entered_name:
        raise AuthFailure(422, "Enter the customer name.")
    name = entered_name or "Walk-in customer"
    prepared_services = []
    service_amount = Decimal("0")
    free_value = Decimal("0")
    wheels = tyre_count or 4
    for item in payload.services:
        if item.name not in _BILL_SERVICES or item.name not in prices:
            raise AuthFailure(422, "Choose a service from the list.")
        rate = _service_rate(prices[item.name], "sedan")
        quantity = wheels if item.name in _PER_WHEEL else 1
        value = money(rate * quantity)
        free = False
        reason = ""
        if item.charge is True:
            free = False
        elif item.charge is False:
            free = True
            reason = "Given free"
        elif tyre_count >= rule.min_tyres and item.name in rule.services:
            free = True
            reason = "With 4 tyres"
        elif bridgestone and item.name == "Nitrogen":
            free = True
            reason = "Bridgestone"
        elif tyre_count == 0 and customer is not None and _follow_up_free(db, customer.id, item.name, rule, today):
            free = True
            reason = "With 4 tyres"
        prepared_services.append(
            {
                "name": item.name,
                "quantity": quantity,
                "rate": rate,
                "value": value,
                "free": free,
                "reason": reason,
            }
        )
        if free:
            free_value += value
        else:
            service_amount += value

    discount = money(payload.discount_percent or 0)
    if discount < 0:
        raise AuthFailure(422, "Discount cannot be negative.")
    if discount:
        _check_discount(db, actor, discount)
        reason = payload.discount_reason or ""
        if reason not in DISCOUNT_REASONS:
            raise AuthFailure(422, "Choose a discount reason.")
    else:
        reason = ""
    offer = Decimal("0")
    discount_amount = money((tyre_amount - offer + service_amount) * discount / Decimal("100"))
    taxable = money(tyre_amount - offer + service_amount - discount_amount)
    profile = _profile(db, workshop_id)
    home_gstin = profile.gstin if profile else ""
    interstate = is_interstate(home_gstin, gstin)
    parts: list[tuple[Decimal, Decimal]] = []
    for line in prepared_lines:
        share = (line["amount"] / tyre_amount) if tyre_amount else Decimal("0")
        parts.append((line["rate"].rate, money((line["amount"] - offer * share) * (1 - discount / Decimal("100")))))
    if service_amount:
        parts.append((service_gst.rate, money(service_amount * (1 - discount / Decimal("100")))))
    gst_amount = Decimal("0")
    grouped: dict[Decimal, Decimal] = {}
    for rate, part in parts:
        grouped[rate] = grouped.get(rate, Decimal("0")) + part
    for rate, part in grouped.items():
        gst_amount += money(money(part) * rate / Decimal("100"))
    gst_amount = money(gst_amount)
    total = money(taxable + gst_amount)
    if payload.paid_amount is None or money(payload.paid_amount) != total:
        raise AuthFailure(422, "Payment amount must match the bill total.")

    if customer is None:
        customer = Customer(
            dealer_setup_id=workshop_id,
            name=name,
            mobile=phone,
            segment=segment,
            gstin=gstin,
            email=email,
        )
        db.add(customer)
        db.flush()
    else:
        customer.name = name
        customer.segment = segment
        if gstin:
            customer.gstin = gstin
        if email:
            customer.email = email
        customer.updated_at = datetime.now(UTC)

    vehicle_no = _text(payload.vehicle_no, 20)
    model = _text(payload.model, 80)
    if vehicle_no:
        key_reg = _reg_key(vehicle_no)
        vehicle = (
            db.query(Vehicle)
            .filter(Vehicle.customer_id == customer.id, Vehicle.reg_key == key_reg)
            .one_or_none()
        )
        if vehicle is None:
            vehicle = Vehicle(customer_id=customer.id, vehicle_no=vehicle_no, reg_key=key_reg)
            db.add(vehicle)
        vehicle.model = model or vehicle.model
        vehicle.size = _text(payload.requirement_size, 32) or vehicle.size
        vehicle.odometer = payload.odometer if payload.odometer is not None else vehicle.odometer

    number, footer_note = _next_number(db, workshop_id, today)
    bill = SalesBill(
        dealer_setup_id=workshop_id,
        customer_id=customer.id,
        number=number,
        footer_note=footer_note,
        idempotency_key=key,
        bill_date=today,
        customer_name=name,
        phone=phone,
        segment=segment,
        vehicle_no=vehicle_no,
        model=model,
        odometer=payload.odometer,
        customer_gstin=gstin,
        email=email,
        payment_mode=payment_mode,
        discount_percent=discount,
        discount_reason=reason,
        discount_amount=discount_amount,
        offer_amount=offer,
        list_amount=money(list_amount),
        tyre_amount=money(tyre_amount),
        service_amount=money(service_amount),
        free_service_value=money(free_value),
        taxable_amount=taxable,
        gst_amount=gst_amount,
        total_amount=total,
        paid_amount=total,
        interstate=interstate,
        service_only=not prepared_lines,
        tyre_count=tyre_count,
        tally_status="Pending",
        requirement_size=_text(payload.requirement_size, 32),
        requirement_qty=payload.requirement_qty,
        current_tyre=_text(payload.current_tyre, 40),
        condition=_text(payload.condition, 20),
        usage=_text(payload.usage, 40),
        wants=_text(payload.wants, 40),
        posted_by=actor.id,
    )
    db.add(bill)
    db.flush()
    for line in prepared_lines:
        db.add(
            SalesBillLine(
                bill_id=bill.id,
                product_id=line["product"].id,
                brand_code=line["brand"].code,
                brand_name=line["brand"].name,
                size=line["size"].label,
                pattern=line["product"].pattern,
                quantity=line["quantity"],
                list_price=line["list_price"],
                rsp_price=money(line["product"].rsp_price) if line["product"].rsp_price is not None else None,
                price=line["price"],
                amount=line["amount"],
                gst_rate=line["rate"].rate,
                hsn=line["product"].hsn or line["rate"].hsn,
            )
        )
        sell_lots(
            db,
            workshop_id=workshop_id,
            product_id=line["product"].id,
            quantity=line["quantity"],
            location_ids=location_ids,
            occurred_on=today,
            actor_id=actor.id,
            note=bill.number,
        )
    for service in prepared_services:
        db.add(
            SalesBillService(
                bill_id=bill.id,
                name=service["name"],
                quantity=service["quantity"],
                rate=service["rate"],
                amount=Decimal("0") if service["free"] else service["value"],
                free=service["free"],
                free_reason=service["reason"],
                gst_rate=service_gst.rate,
                hsn=service_gst.hsn,
            )
        )
    if total > 0:
        db.add(
            CustomerPayment(
                bill_id=bill.id,
                customer_id=customer.id,
                amount=total,
                mode=payment_mode,
                paid_on=today,
                actor_user_id=actor.id,
            )
        )
    _record(db, workshop_id, "billing.posted", bill.number, actor_id=actor.id, subject_id=None)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = (
            db.query(SalesBill)
            .filter(SalesBill.dealer_setup_id == workshop_id, SalesBill.idempotency_key == key)
            .one_or_none()
        )
        if existing is None:
            raise
        return _invoice(db, existing), False
    db.refresh(bill)
    return _invoice(db, bill), True


def list_bills(db: Session, actor: User) -> dict:
    rows = (
        db.query(SalesBill)
        .filter(SalesBill.dealer_setup_id == actor.dealer_setup_id)
        .order_by(SalesBill.bill_date.desc(), SalesBill.id.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": row.id,
                "number": row.number,
                "date": row.bill_date.isoformat(),
                "customer": row.customer_name,
                "vehicle": row.vehicle_no,
                "tyres": None if row.service_only else row.tyre_count,
                "amount": float(row.total_amount),
                "payment": row.payment_mode,
                "tally": row.tally_status,
                "service_only": row.service_only,
            }
            for row in rows
        ]
    }


def read_bill(db: Session, actor: User, bill_id: int) -> dict:
    bill = db.get(SalesBill, bill_id)
    if bill is None or bill.dealer_setup_id != actor.dealer_setup_id:
        raise AuthFailure(404, "Bill not found.")
    return _invoice(db, bill)


def save_lost_sale(db: Session, actor: User, payload: LostSaleCreate) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    phone = _optional_phone(payload.phone)
    reason = payload.reason or ""
    if reason not in LOST_SALE_REASONS:
        raise AuthFailure(422, "Choose why they didn’t buy.")
    size = _text(payload.size, 32)
    if not size:
        raise AuthFailure(422, "Choose a tyre size.")
    quantity = payload.quantity or 0
    if quantity < 1:
        raise AuthFailure(422, "Enter a quantity of at least 1.")
    name = _text(payload.name, 120) or "Walk-in customer"
    if payload.customer_id is not None:
        customer = db.get(Customer, payload.customer_id)
        if customer is None or customer.dealer_setup_id != workshop_id:
            raise AuthFailure(404, "Customer not found.")
        if phone and customer.mobile and customer.mobile != phone:
            raise AuthFailure(422, "That mobile does not match the selected customer.")
        name = customer.name
        if phone is None:
            phone = customer.mobile
    requirement = f"{quantity} × {size} · {reason}"
    try:
        enquiry = EnquiryService(db).create_enquiry(
            EnquiryCreate(
                customer_name=name,
                mobile=phone,
                source="walk_in_no_purchase",
                requirement=requirement,
            ),
            mobile_required=False,
        )
    except CrmError as exc:
        db.rollback()
        raise AuthFailure(exc.status_code, exc.detail) from exc
    row = LostSale(
        dealer_setup_id=workshop_id,
        enquiry_id=enquiry.id,
        lost_on=workshop_today(),
        customer_name=name,
        phone=phone,
        vehicle_no=_text(payload.vehicle_no, 20),
        size=size,
        quantity=quantity,
        reason=reason,
        actor_user_id=actor.id,
    )
    db.add(row)
    _record(db, workshop_id, "billing.lost_sale", requirement, actor_id=actor.id, subject_id=None)
    db.commit()
    return {
        "id": row.id,
        "reason": row.reason,
        "size": row.size,
        "quantity": row.quantity,
        "enquiry_id": enquiry.id,
        "message": f"Saved: {reason} · {quantity} × {size}. Added to CRM → Enquiries for a call back.",
    }


def purchase_history(
    db: Session,
    actor: User,
    *,
    customer_id: int | None,
    phone: str | None,
    page: int,
    page_size: int,
) -> dict:
    """Read every bill for one customer in the signed-in workshop. Does not write."""
    if (customer_id is None) == (phone is None or not str(phone).strip()):
        raise AuthFailure(422, "Look up purchase history by customer ID or mobile number.")
    if page < 1:
        raise AuthFailure(422, "Page must be 1 or higher.")
    if page_size < 1 or page_size > 100:
        raise AuthFailure(422, "Page size must be between 1 and 100.")
    workshop_id = actor.dealer_setup_id
    query = db.query(Customer).filter(Customer.dealer_setup_id == workshop_id)
    if customer_id is not None:
        customer = query.filter(Customer.id == customer_id).one_or_none()
    else:
        customer = query.filter(Customer.mobile == _phone(phone)).one_or_none()
    if customer is None:
        raise AuthFailure(404, "Customer not found.")
    vehicles = (
        db.query(Vehicle)
        .filter(Vehicle.customer_id == customer.id)
        .order_by(Vehicle.id)
        .all()
    )
    bill_query = db.query(SalesBill).filter(
        SalesBill.dealer_setup_id == workshop_id,
        SalesBill.customer_id == customer.id,
    )
    total = bill_query.count()
    bills = (
        bill_query.order_by(SalesBill.bill_date.desc(), SalesBill.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    bill_ids = [bill.id for bill in bills]
    lines_by: dict[int, list[SalesBillLine]] = {bill_id: [] for bill_id in bill_ids}
    services_by: dict[int, list[SalesBillService]] = {bill_id: [] for bill_id in bill_ids}
    payments_by: dict[int, CustomerPayment] = {}
    if bill_ids:
        for line in (
            db.query(SalesBillLine)
            .filter(SalesBillLine.bill_id.in_(bill_ids))
            .order_by(SalesBillLine.id)
            .all()
        ):
            lines_by[line.bill_id].append(line)
        for service in (
            db.query(SalesBillService)
            .filter(SalesBillService.bill_id.in_(bill_ids))
            .order_by(SalesBillService.id)
            .all()
        ):
            services_by[service.bill_id].append(service)
        for payment in db.query(CustomerPayment).filter(CustomerPayment.bill_id.in_(bill_ids)).all():
            payments_by[payment.bill_id] = payment
    return {
        "customer": {
            "id": customer.id,
            "name": customer.name,
            "mobile": customer.mobile,
            "segment": customer.segment,
            "gstin": customer.gstin,
            "email": customer.email,
            "vehicles": [
                {
                    "vehicle_no": row.vehicle_no,
                    "model": row.model,
                    "size": row.size,
                    "odometer": row.odometer,
                }
                for row in vehicles
            ],
        },
        "page": page,
        "page_size": page_size,
        "total": total,
        "bills": [
            _history_bill(bill, lines_by[bill.id], services_by[bill.id], payments_by.get(bill.id))
            for bill in bills
        ],
    }


def _history_bill(
    bill: SalesBill,
    lines: list[SalesBillLine],
    services: list[SalesBillService],
    payment: CustomerPayment | None,
) -> dict:
    return {
        "id": bill.id,
        "number": bill.number,
        "date": bill.bill_date.isoformat(),
        "vehicle_no": bill.vehicle_no,
        "model": bill.model,
        "odometer": bill.odometer,
        "taxable": float(bill.taxable_amount),
        "gst": float(bill.gst_amount),
        "total": float(bill.total_amount),
        "payment_mode": bill.payment_mode,
        "paid_amount": float(bill.paid_amount),
        "paid_on": payment.paid_on.isoformat() if payment is not None else None,
        "service_only": bill.service_only,
        "lines": [
            {
                "id": line.id,
                "brand_code": line.brand_code,
                "brand_name": line.brand_name,
                "pattern": line.pattern,
                "size": line.size,
                "quantity": line.quantity,
                "price": float(line.price),
                "amount": float(line.amount),
                "gst_rate": float(line.gst_rate),
                "hsn": line.hsn,
            }
            for line in lines
        ],
        "services": [
            {
                "name": service.name,
                "quantity": service.quantity,
                "rate": float(service.rate),
                "amount": float(service.amount),
                "free": service.free,
                "free_reason": service.free_reason,
                "gst_rate": float(service.gst_rate),
                "hsn": service.hsn,
            }
            for service in services
        ],
    }
