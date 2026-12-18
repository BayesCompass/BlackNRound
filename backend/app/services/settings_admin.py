"""Business details, GST filing, suppliers, and the four-step setup wizard.

Sample dealer, staff, and supplier rows from the reference file are not loaded.
Opening stock is not written here. Purchases already write the shared stock lots. The Settings dialog will call that same writer later.
"""

import base64
import re
from datetime import UTC, datetime

from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.errors import AuthFailure
from app.models.access import DiscountLimits, Location, User
from app.models.billing import SalesBill
from app.models.settings import BRAND_IDS, BusinessProfile, Supplier
from app.schemas.access_admin import DiscountUpdate, LocationCreate
from app.schemas.settings import BillingRulesUpdate, BusinessUpdate, GstUpdate, LogoUpdate, SupplierWrite, WizardFinish
from app.services.access_admin import create_location, location_has_stock_history, location_tyre_count, remove_location, update_discount_limits
from app.services.auth import _record, _workshop_id
from app.utils.dates import workshop_today

_GSTIN = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_EMAIL = re.compile(r".+@.+\..+")
_GSTIN_MESSAGE = "That GSTIN doesn’t look right: 15 characters, e.g. 32ABCDE1234F1Z5."
_STATES = {
    "32": "Kerala",
    "33": "Tamil Nadu",
    "29": "Karnataka",
    "27": "Maharashtra",
    "36": "Telangana",
    "37": "Andhra Pradesh",
    "07": "Delhi",
    "24": "Gujarat",
    "34": "Puducherry",
}
_LOGO_LIMIT = 400 * 1024


def state_of(gstin: str) -> str:
    code = (gstin or "")[:2]
    if not re.fullmatch(r"\d\d", code):
        return ""
    return _STATES.get(code, f"State code {code}")


def _lock(db: Session) -> int:
    return _workshop_id(db, lock=True)


def _short_code(name: str) -> str:
    letters = [word[0] for word in name.split() if word]
    return "".join(letters)[:2].upper()


def _profile(db: Session, workshop_id: int) -> BusinessProfile:
    row = db.query(BusinessProfile).filter(BusinessProfile.dealer_setup_id == workshop_id).one_or_none()
    if row is not None:
        return row
    today = workshop_today()
    start = today.year if today.month >= 4 else today.year - 1
    count = db.query(func.count(SalesBill.id)).filter(SalesBill.dealer_setup_id == workshop_id).scalar() or 0
    row = BusinessProfile(
        dealer_setup_id=workshop_id,
        bill_prefix=f"INV/{str(start)[2:]}-{str(start + 1)[2:]}/",
        next_bill_number=int(count) + 1,
    )
    db.add(row)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        _workshop_id(db, lock=True)
        return db.query(BusinessProfile).filter(BusinessProfile.dealer_setup_id == workshop_id).one()
    return row


def _business_payload(row: BusinessProfile, message: str | None = None) -> dict[str, object]:
    return {
        "trade_name": row.trade_name,
        "legal_name": row.legal_name,
        "gstin": row.gstin,
        "phone": row.phone,
        "email": row.email,
        "address": row.address,
        "logo": row.logo,
        "short_code": row.short_code,
        "home_state": state_of(row.gstin),
        "gst_filing": row.gst_filing,
        "ca_name": row.ca_name,
        "ca_email": row.ca_email,
        "message": message,
    }


def read_business(db: Session, actor: User) -> dict[str, object]:
    workshop_id = _lock(db)
    return _business_payload(_profile(db, workshop_id))


def update_business(db: Session, actor: User, payload: BusinessUpdate) -> dict[str, object]:
    workshop_id = _lock(db)
    if not payload.trade_name:
        raise AuthFailure(422, "Enter the trade name.")
    if not _GSTIN.fullmatch(payload.gstin):
        raise AuthFailure(422, _GSTIN_MESSAGE)
    _require_email(payload.email)
    row = _profile(db, workshop_id)
    row.trade_name = payload.trade_name
    row.legal_name = payload.legal_name or payload.trade_name
    row.gstin = payload.gstin
    row.phone = payload.phone
    row.email = payload.email
    if payload.address:
        row.address = payload.address
    row.short_code = _short_code(payload.trade_name)
    row.updated_at = datetime.now(UTC)
    _record(db, workshop_id, "business.updated", "Updated business details", actor_id=actor.id, subject_id=None)
    return _business_payload(row, "Business details saved.")


def update_gst(db: Session, actor: User, payload: GstUpdate) -> dict[str, object]:
    workshop_id = _lock(db)
    if payload.ca_email and _EMAIL.fullmatch(payload.ca_email) is None:
        raise AuthFailure(422, "That email doesn’t look right.")
    row = _profile(db, workshop_id)
    row.gst_filing = payload.gst_filing
    row.ca_name = payload.ca_name
    row.ca_email = payload.ca_email
    row.updated_at = datetime.now(UTC)
    detail = f"Set GST filing to {payload.gst_filing}"
    if payload.ca_name:
        detail += f" · CA {payload.ca_name}"
    _record(db, workshop_id, "gst.updated", detail, actor_id=actor.id, subject_id=None)
    return _business_payload(row, f"Saved. Reminders now follow {payload.gst_filing.lower()} filing.")


def _decoded_logo(value: str) -> bytes:
    if not value.startswith("data:image/") or ";base64," not in value:
        raise AuthFailure(422, "Use a logo under 400 KB.")
    encoded = value.split(";base64,", 1)[1]
    try:
        raw = base64.b64decode(encoded, validate=True)
    except ValueError as exc:
        raise AuthFailure(422, "Use a logo under 400 KB.") from exc
    if len(raw) > _LOGO_LIMIT:
        raise AuthFailure(422, "Use a logo under 400 KB.")
    return raw


def update_logo(db: Session, actor: User, payload: LogoUpdate) -> dict[str, object]:
    workshop_id = _lock(db)
    _decoded_logo(payload.logo)
    row = _profile(db, workshop_id)
    row.logo = payload.logo
    row.updated_at = datetime.now(UTC)
    _record(db, workshop_id, "business.logo_added", "Added a logo to the bill", actor_id=actor.id, subject_id=None)
    return _business_payload(row, "Logo added to the bill.")


def remove_logo(db: Session, actor: User) -> dict[str, object]:
    workshop_id = _lock(db)
    row = _profile(db, workshop_id)
    row.logo = None
    row.updated_at = datetime.now(UTC)
    _record(db, workshop_id, "business.logo_removed", "Removed the logo from the bill", actor_id=actor.id, subject_id=None)
    return _business_payload(row)


def _supplier_payload(row: Supplier, message: str | None = None) -> dict[str, object]:
    return {
        "id": row.id,
        "name": row.name,
        "gstin": row.gstin,
        "contact": row.contact,
        "phone": row.phone,
        "email": row.email,
        "credit_days": row.credit_days,
        "brands": list(row.brands or []),
        "home_state": state_of(row.gstin),
        "message": message,
    }


def _check_supplier(payload: SupplierWrite, current: Supplier | None, db: Session, workshop_id: int) -> None:
    if not payload.name:
        raise AuthFailure(422, "Enter the supplier name.")
    if payload.gstin and _GSTIN.fullmatch(payload.gstin) is None:
        raise AuthFailure(422, _GSTIN_MESSAGE)
    _require_email(payload.email)
    unknown = [brand for brand in payload.brands if brand not in BRAND_IDS]
    if unknown:
        raise AuthFailure(422, "Choose a brand from the list.")
    taken = (
        db.query(Supplier.id)
        .filter(
            Supplier.dealer_setup_id == workshop_id,
            func.lower(Supplier.name) == payload.name.lower(),
        )
        .all()
    )
    if any(row.id != (current.id if current else None) for row in taken):
        raise AuthFailure(409, "A supplier with that name already exists.")


def list_suppliers(db: Session, actor: User) -> dict[str, object]:
    rows = (
        db.query(Supplier)
        .filter(Supplier.dealer_setup_id == actor.dealer_setup_id)
        .order_by(Supplier.id)
        .all()
    )
    return {"items": [_supplier_payload(row) for row in rows]}


def create_supplier(db: Session, actor: User, payload: SupplierWrite) -> dict[str, object]:
    workshop_id = _lock(db)
    _check_supplier(payload, None, db, workshop_id)
    row = Supplier(
        dealer_setup_id=workshop_id,
        name=payload.name,
        gstin=payload.gstin,
        contact=payload.contact,
        phone=payload.phone,
        email=payload.email,
        credit_days=payload.credit_days,
        brands=list(dict.fromkeys(payload.brands)),
    )
    db.add(row)
    try:
        db.flush()
    except IntegrityError as exc:
        raise AuthFailure(409, "A supplier with that name already exists.") from exc
    _record(db, workshop_id, "supplier.created", f"Added supplier {row.name}", actor_id=actor.id, subject_id=None)
    extra = "" if row.gstin else " · add the GSTIN to claim back GST on their bills"
    return _supplier_payload(row, f"{row.name} added{extra}.")


def update_supplier(db: Session, actor: User, supplier_id: int, payload: SupplierWrite) -> dict[str, object]:
    workshop_id = _lock(db)
    row = (
        db.query(Supplier)
        .filter(Supplier.id == supplier_id, Supplier.dealer_setup_id == workshop_id)
        .one_or_none()
    )
    if row is None:
        raise AuthFailure(404, "That supplier was not found.")
    _check_supplier(payload, row, db, workshop_id)
    row.name = payload.name
    row.gstin = payload.gstin
    row.contact = payload.contact
    row.phone = payload.phone
    row.email = payload.email
    row.credit_days = payload.credit_days
    row.brands = list(dict.fromkeys(payload.brands))
    row.updated_at = datetime.now(UTC)
    try:
        db.flush()
    except IntegrityError as exc:
        raise AuthFailure(409, "A supplier with that name already exists.") from exc
    _record(db, workshop_id, "supplier.updated", f"Updated supplier {row.name}", actor_id=actor.id, subject_id=None)
    return _supplier_payload(row, f"{row.name} saved.")


def _owner(db: Session, actor: User) -> User:
    if actor.role == "owner" and actor.is_active:
        return actor
    owner = (
        db.query(User)
        .filter(User.dealer_setup_id == actor.dealer_setup_id, User.role == "owner", User.is_active.is_(True))
        .order_by(User.id)
        .first()
    )
    if owner is None:
        raise AuthFailure(409, "The workshop must keep one active owner.")
    return owner


_LOGIN_MOBILE = re.compile(r"^[6-9][0-9]{9}$")
_LOGIN_MOBILE_MESSAGE = "Enter a 10-digit mobile number starting with 6, 7, 8 or 9; it is used to sign in."


def _digits(mobile: str) -> str:
    return re.sub(r"\D", "", mobile)


def _require_email(value: str) -> None:
    if value and _EMAIL.fullmatch(value) is None:
        raise AuthFailure(422, "That email doesn’t look right.")


def finish_wizard(db: Session, actor: User, payload: WizardFinish) -> dict[str, object]:
    workshop_id = _lock(db)
    if not payload.trade_name:
        raise AuthFailure(422, "Enter the shop name.")
    if not _GSTIN.fullmatch(payload.gstin):
        raise AuthFailure(422, _GSTIN_MESSAGE)
    if not payload.address:
        raise AuthFailure(422, "Enter the shop address; it goes on every bill.")
    if not payload.owner_name:
        raise AuthFailure(422, "Enter the owner’s name.")
    mobile = _digits(payload.owner_mobile)
    if _LOGIN_MOBILE.fullmatch(mobile) is None:
        raise AuthFailure(422, _LOGIN_MOBILE_MESSAGE)
    _require_email(payload.owner_email)
    _require_email(payload.ca_email)
    shop_name = payload.shop_name or "Shop"
    names = payload.godown_names
    folded = [shop_name.lower(), *[name.lower() for name in names]]
    if len(folded) != len(set(folded)):
        raise AuthFailure(409, "A location with that name already exists.")
    for name in names:
        if len(name) > 120:
            raise AuthFailure(422, "Enter a name.")

    row = _profile(db, workshop_id)
    row.trade_name = payload.trade_name
    row.legal_name = payload.legal_name or payload.trade_name
    row.gstin = payload.gstin
    row.phone = payload.phone
    row.address = payload.address
    row.short_code = _short_code(payload.trade_name)
    row.gst_filing = payload.gst_filing
    row.ca_name = payload.ca_name
    row.ca_email = payload.ca_email
    row.updated_at = datetime.now(UTC)

    owner = _owner(db, actor)
    owner.name = payload.owner_name
    owner.email = payload.owner_email or None
    if owner.mobile != mobile:
        taken = db.query(User.id).filter(User.mobile == mobile, User.id != owner.id).first()
        if taken is not None:
            raise AuthFailure(409, "That mobile number is already used.")
        owner.mobile = mobile
    owner.updated_at = datetime.now(UTC)

    main = (
        db.query(Location)
        .filter(Location.dealer_setup_id == workshop_id, Location.is_main.is_(True))
        .one()
    )
    main.name = shop_name
    main.updated_at = datetime.now(UTC)
    others = (
        db.query(Location)
        .filter(
            Location.dealer_setup_id == workshop_id,
            Location.is_main.is_(False),
            Location.is_active.is_(True),
        )
        .order_by(Location.id)
        .all()
    )
    kept: list[str] = []
    for index, location in enumerate(others):
        if index < len(names):
            location.name = names[index]
            location.updated_at = datetime.now(UTC)
        elif location_tyre_count(db, location.id) or location_has_stock_history(db, location.id):
            kept.append(location.name)
        else:
            remove_location(db, actor, location.id, announce=False)
    db.flush()
    for name in names[len(others) :]:
        create_location(
            db,
            actor,
            LocationCreate(name=name, location_type="godown"),
            announce=False,
        )
    try:
        db.flush()
    except IntegrityError as exc:
        message = str(getattr(exc, "orig", exc))
        if "mobile" in message:
            raise AuthFailure(409, "That mobile number is already used.") from exc
        if "email" in message:
            raise AuthFailure(409, "That email is already used.") from exc
        raise AuthFailure(409, "A location with that name already exists.") from exc
    _record(db, workshop_id, "setup.completed", "Completed shop setup", actor_id=actor.id, subject_id=None)
    message = "Setup saved."
    if kept:
        message += " Kept " + ", ".join(kept) + ": stock was already recorded there."
    return _business_payload(row, message)


def _percent(value: Decimal) -> str:
    return format(Decimal(value).quantize(Decimal("0.01")), "f")


def _bill_label(prefix: str, number: int) -> str:
    return f"{prefix}{number:04d}"


def _rules_payload(db: Session, workshop_id: int, row: BusinessProfile, message: str | None = None) -> dict[str, object]:
    limits = db.query(DiscountLimits).filter(DiscountLimits.dealer_setup_id == workshop_id).one_or_none()
    return {
        "bill_prefix": row.bill_prefix,
        "next_bill_number": row.next_bill_number,
        "next_bill_label": _bill_label(row.bill_prefix, row.next_bill_number),
        "bill_footer": row.bill_footer,
        "owner_percent": _percent(limits.owner_percent) if limits else "15.00",
        "manager_percent": _percent(limits.manager_percent) if limits else "10.00",
        "counter_percent": _percent(limits.counter_percent) if limits else "5.00",
        "message": message,
    }


def read_billing_rules(db: Session, actor: User) -> dict[str, object]:
    workshop_id = _lock(db)
    return _rules_payload(db, workshop_id, _profile(db, workshop_id))


def update_billing_rules(db: Session, actor: User, payload: BillingRulesUpdate) -> dict[str, object]:
    workshop_id = _lock(db)
    if not payload.bill_prefix:
        raise AuthFailure(422, "Enter a bill number prefix.")
    label = _bill_label(payload.bill_prefix, payload.next_bill_number)
    if len(label) > 40:
        raise AuthFailure(422, "The bill number is too long. Shorten the prefix.")
    taken = (
        db.query(SalesBill.id)
        .filter(SalesBill.dealer_setup_id == workshop_id, SalesBill.number == label)
        .first()
    )
    if taken is not None:
        raise AuthFailure(422, "That bill number is already used.")
    row = _profile(db, workshop_id)
    row.bill_prefix = payload.bill_prefix
    row.next_bill_number = payload.next_bill_number
    row.bill_footer = payload.bill_footer
    row.updated_at = datetime.now(UTC)
    update_discount_limits(
        db,
        actor,
        DiscountUpdate(
            owner_percent=payload.owner_percent,
            manager_percent=payload.manager_percent,
            counter_percent=payload.counter_percent,
        ),
    )
    _record(db, workshop_id, "billing.rules_updated", "Updated billing rules", actor_id=actor.id, subject_id=None)
    return _rules_payload(db, workshop_id, row, "Billing rules saved.")
