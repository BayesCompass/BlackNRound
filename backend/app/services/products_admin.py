"""Product catalogue, prices, discounts, schemes, GST rates, and service rates.

The first read creates the statutory GST categories, the eight brand names,
zero-value discount rows, and the built-in service price list. It does not
copy sample tyres, sample discount percentages, schemes, vehicles, or stock.

Stock lots are not created here. Quantity on the price grid stays 0 until
Inward stores lots against products.id and locations.id.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.errors import AuthFailure
from app.auth.permissions import capabilities_for
from app.models.access import User
from app.models.products import (
    BRANDS,
    GST_CATEGORIES,
    SPEED_RATINGS,
    BrandDiscount,
    CatalogueBrand,
    FreeServiceRule,
    GstCategory,
    GstRateHistory,
    PriceVersion,
    PriceVersionLine,
    Product,
    Scheme,
    ServicePrice,
    TyreSize,
)
from app.schemas.products import (
    DiscountListWrite,
    GstRateUpdate,
    PriceListSave,
    PriceUpdate,
    ProductCreate,
    ProductDiscountCreate,
    ProductDiscountUpdate,
    SchemeCreate,
    ServicesUpdate,
)
from app.services.auth import _record, _workshop_id
from app.services.inventory import purchase_measure, unsold_by_product
from app.services.product_cost import below_rating, landing_cost
from app.utils.dates import workshop_today

_FILL = "Fill in pattern, load index and the three prices."
_DUPLICATE = "This product is already in the catalogue."
_GST = "Enter a GST % and the HSN / SAC code."
_SCHEME = "Add a target and both dates to save the scheme."
_AMOUNT = "Enter the discount amount."
_GROUPS = ("All SKUs", '16" and above', '15" and above', '14" and below')
_GENERAL = (
    ("trade", "Trade discount", "on", "%", "All SKUs", ""),
    ("cash", "Cash / prompt payment", "on", "%", "All SKUs", "Paid within 7 days"),
    ("qtr", "Quarterly discount", "after", "%", "All SKUs", "On quarter purchase"),
    ("yr", "Yearly discount", "after", "%", "All SKUs", "On FY purchase"),
    ("fg", "Free goods", "on", "Buy N get M", "All SKUs", ""),
    ("early", "Early bird", "on", "%", "All SKUs", "Order or pay by the 10th of the month"),
    ("slab", "Monthly volume slab", "after", "%", "All SKUs", "Monthly purchase above the brand’s slab"),
    ("pp", "Price protection", "after", "₹/tyre", "All SKUs", "On stock held when the list price drops"),
    ("frt", "Freight support", "on", "₹/tyre", "All SKUs", "Transport cost borne by the brand"),
)
_SERVICES = (
    ("Alignment", "per car", True, 0, 450, 550, 750, 750),
    ("Balancing", "per wheel", False, 60, 0, 0, 0, 0),
    ("Rotation", "per car", False, 200, 0, 0, 0, 0),
    ("Puncture", "per tyre", False, 150, 0, 0, 0, 0),
    ("Nitrogen", "per car", False, 30, 0, 0, 0, 0),
    ("Valve", "per wheel", False, 50, 0, 0, 0, 0),
    ("Fitting", "per tyre", False, 0, 0, 0, 0, 0),
    ("Alloy repair", "per wheel", False, 1200, 0, 0, 0, 0),
)
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _sold_since(db: Session, workshop_id: int, start: date) -> dict[int, int]:
    from sqlalchemy import func

    from app.models.billing import SalesBill, SalesBillLine

    rows = (
        db.query(SalesBillLine.product_id, func.coalesce(func.sum(SalesBillLine.quantity), 0))
        .join(SalesBill, SalesBill.id == SalesBillLine.bill_id)
        .filter(SalesBill.dealer_setup_id == workshop_id, SalesBill.bill_date >= start)
        .group_by(SalesBillLine.product_id)
        .all()
    )
    return {int(product_id): int(quantity) for product_id, quantity in rows}


def _lock(db: Session) -> int:
    return _workshop_id(db, lock=True)


def _money(value: Decimal | float | int) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


def _num(value: Decimal | float | int | None) -> float | None:
    if value is None:
        return None
    return float(value)


def _listed_price(value: Decimal | float | int | None) -> Decimal | None:
    """Keep a missing supplier or selling price blank. Do not invent a substitute."""
    if value is None:
        return None
    if value <= 0:
        raise AuthFailure(422, "Enter a price above 0.")
    return _money(value)


def _incl(amount: float | None, rate: float) -> float | None:
    if amount is None:
        return None
    return round(amount * (1 + rate / 100))


def _fmt(day: date) -> str:
    return f"{day.day} {_MONTHS[day.month - 1]} {day.year}"


def ensure_catalogue(db: Session, workshop_id: int) -> None:
    """Reference categories and empty brand rows. Existing workshop rows are left as they are."""
    if db.query(GstCategory.id).filter(GstCategory.dealer_setup_id == workshop_id).first() is None:
        for code, name, hsn, rate, is_service in GST_CATEGORIES:
            effective = "2026 notification (confirm date with CA)" if code == "retreadtr" else "22 Sep 2025"
            db.add(
                GstCategory(
                    dealer_setup_id=workshop_id,
                    code=code,
                    name=name,
                    hsn=hsn,
                    rate=rate,
                    effective_from=effective,
                    is_service=is_service,
                )
            )
    existing_brands = {
        row.code
        for row in db.query(CatalogueBrand.code).filter(CatalogueBrand.dealer_setup_id == workshop_id)
    }
    if not existing_brands or any(code not in existing_brands for code, _name, _color in BRANDS):
        for code, name, color in BRANDS:
            if code in existing_brands:
                continue
            brand = CatalogueBrand(dealer_setup_id=workshop_id, code=code, name=name, color=color)
            db.add(brand)
            db.flush()
            for kind, label, mode, unit, applies_to, condition in _GENERAL:
                db.add(
                    BrandDiscount(
                        dealer_setup_id=workshop_id,
                        brand_id=brand.id,
                        kind=kind,
                        name=label,
                        mode=mode,
                        value=Decimal("0"),
                        unit=unit,
                        applies_to=applies_to,
                        condition=condition,
                        get_count=1,
                    )
                )
    for brand in db.query(CatalogueBrand).filter(CatalogueBrand.dealer_setup_id == workshop_id):
        has_discount = (
            db.query(BrandDiscount.id)
            .filter(BrandDiscount.brand_id == brand.id, BrandDiscount.kind != "pd")
            .first()
        )
        if has_discount is not None:
            continue
        for kind, label, mode, unit, applies_to, condition in _GENERAL:
            db.add(
                BrandDiscount(
                    dealer_setup_id=workshop_id,
                    brand_id=brand.id,
                    kind=kind,
                    name=label,
                    mode=mode,
                    value=Decimal("0"),
                    unit=unit,
                    applies_to=applies_to,
                    condition=condition,
                    get_count=1,
                )
            )
    if db.query(ServicePrice.id).filter(ServicePrice.dealer_setup_id == workshop_id).first() is None:
        for name, unit, by_class, flat_price, hatch, sedan, muv, suv in _SERVICES:
            db.add(
                ServicePrice(
                    dealer_setup_id=workshop_id,
                    name=name,
                    unit=unit,
                    by_class=by_class,
                    flat_price=Decimal(flat_price),
                    hatch=Decimal(hatch),
                    sedan=Decimal(sedan),
                    muv=Decimal(muv),
                    suv=Decimal(suv),
                )
            )
    if db.query(FreeServiceRule.id).filter(FreeServiceRule.dealer_setup_id == workshop_id).first() is None:
        db.add(
            FreeServiceRule(
                dealer_setup_id=workshop_id,
                min_tyres=4,
                follow_up_days=30,
                services=["Alignment", "Balancing"],
            )
        )
    db.flush()


def _brand(db: Session, workshop_id: int, code: str) -> CatalogueBrand:
    row = (
        db.query(CatalogueBrand)
        .filter(CatalogueBrand.dealer_setup_id == workshop_id, CatalogueBrand.code == code)
        .one_or_none()
    )
    if row is None:
        raise AuthFailure(422, "Choose a brand.")
    return row


def _catalogue(db: Session, actor: User, message: str | None = None) -> dict:
    workshop_id = _lock(db)
    ensure_catalogue(db, workshop_id)
    apply_due_prices(db, workshop_id)
    caps = capabilities_for(actor.role)
    see_cost = bool(caps["see_cost"])
    today = workshop_today()
    brands = (
        db.query(CatalogueBrand)
        .filter(CatalogueBrand.dealer_setup_id == workshop_id)
        .order_by(CatalogueBrand.id)
        .all()
    )
    brand_by_id = {row.id: row for row in brands}
    gst_rows = (
        db.query(GstCategory).filter(GstCategory.dealer_setup_id == workshop_id).order_by(GstCategory.id).all()
    )
    gst_by_code = {row.code: row for row in gst_rows}
    sizes = db.query(TyreSize).filter(TyreSize.dealer_setup_id == workshop_id).order_by(TyreSize.label).all()
    size_by_id = {row.id: row for row in sizes}
    products = db.query(Product).filter(Product.dealer_setup_id == workshop_id).order_by(Product.id).all()
    discounts = (
        db.query(BrandDiscount)
        .filter(BrandDiscount.dealer_setup_id == workshop_id)
        .order_by(BrandDiscount.id)
        .all()
    )
    discounts_by_brand: dict[int, list[BrandDiscount]] = {}
    for row in discounts:
        discounts_by_brand.setdefault(row.brand_id, []).append(row)
    versions = (
        db.query(PriceVersion)
        .filter(PriceVersion.dealer_setup_id == workshop_id)
        .order_by(PriceVersion.brand_id, PriceVersion.version)
        .all()
    )
    current_ids: set[int] = set()
    for brand in brands:
        eligible = [row for row in versions if row.brand_id == brand.id and row.effective_on <= today]
        if eligible:
            current_ids.add(eligible[-1].id)
    schemes = db.query(Scheme).filter(Scheme.dealer_setup_id == workshop_id).order_by(Scheme.id).all()
    services = (
        db.query(ServicePrice).filter(ServicePrice.dealer_setup_id == workshop_id).order_by(ServicePrice.id).all()
    )
    free_rule = db.query(FreeServiceRule).filter(FreeServiceRule.dealer_setup_id == workshop_id).one()
    history = (
        db.query(GstRateHistory)
        .join(GstCategory, GstCategory.id == GstRateHistory.category_id)
        .filter(GstCategory.dealer_setup_id == workshop_id)
        .order_by(GstRateHistory.id.desc())
        .all()
    )
    counts: dict[str, int] = {}
    stock = unsold_by_product(db, workshop_id)
    sold_recent = _sold_since(db, workshop_id, today - timedelta(days=90))
    product_items = []
    for product in products:
        brand = brand_by_id[product.brand_id]
        size = size_by_id[product.size_id]
        gst = gst_by_code[product.gst_code]
        counts[product.gst_code] = counts.get(product.gst_code, 0) + 1
        rate = _num(gst.rate)
        selling = _num(product.selling_price)
        rsp = _num(product.rsp_price)
        item: dict = {
            "id": product.id,
            "brand_code": brand.code,
            "brand_name": brand.name,
            "color": brand.color,
            "size": size.label,
            "pattern": product.pattern,
            "load_index": product.load_index,
            "speed_rating": product.speed_rating,
            "required_load": size.required_load,
            "required_speed": size.required_speed,
            "below": below_rating(product.load_index, product.speed_rating, size.required_load, size.required_speed),
            "gst_code": gst.code,
            "gst_name": gst.name,
            "hsn": product.hsn or gst.hsn,
            "gst_rate": rate,
            "selling": selling,
            "mrp_incl": _num(product.mrp),
            "rsp_incl": _incl(rsp, rate),
            "selling_incl": _incl(selling, rate),
            "sku": product.sku,
            "mrp": _num(product.mrp),
            "extra_load": bool(product.extra_load),
            "added_by_shop": product.added_by_shop,
            "unit_of_measure": product.unit_of_measure,
            "is_active": product.is_active,
            "stock": stock.get(product.id, 0),
            "sold_90": sold_recent.get(product.id, 0),
        }
        if see_cost:
            rows = [
                {
                    "kind": row.kind,
                    "name": row.name,
                    "mode": row.mode,
                    "value": _num(row.value),
                    "unit": row.unit,
                    "applies_to": row.applies_to,
                    "get_count": row.get_count,
                    "starts_on": row.starts_on,
                    "ends_on": row.ends_on,
                }
                for row in discounts_by_brand.get(brand.id, [])
            ]
            item["invoice"] = _num(product.invoice_price)
            item["basic_dealer_price"] = _num(product.basic_dealer_price)
            item["rsp"] = rsp
            item["incentive"] = _num(product.incentive)
            item["incentive_on_bill"] = product.incentive_on_bill
            if item["invoice"] is not None and selling is not None:
                item["cost"] = landing_cost(
                    product_id=product.id,
                    size=size.label,
                    invoice=item["invoice"],
                    selling=selling,
                    incentive=item["incentive"],
                    incentive_on_bill=product.incentive_on_bill,
                    discounts=rows,
                    today=today,
                )
        product_items.append(item)
    scheme_items = [
        _scheme_item(
            row,
            brand_by_id[row.brand_id],
            today,
            purchase_measure(db, workshop_id, row.brand_id, row.target_type, row.starts_on, row.ends_on),
        )
        for row in schemes
    ]
    return {
        "can_change_prices": bool(caps["change_prices"]),
        "can_edit_gst": actor.role in {"owner", "accounts"},
        "see_cost": see_cost,
        "see_margin": bool(caps["see_margin"]),
        "brands": [
            {
                "code": row.code,
                "name": row.name,
                "color": row.color,
                "tread": row.tread,
                "warranty_years": row.warranty_years,
                "claimed_km": row.claimed_km,
                "line_name": row.line_name,
            }
            for row in brands
        ],
        "sizes": [
            {"label": row.label, "required_load": row.required_load, "required_speed": row.required_speed}
            for row in sizes
        ],
        "gst": [
            {
                "code": row.code,
                "name": row.name,
                "hsn": row.hsn,
                "rate": _num(row.rate),
                "effective_from": row.effective_from,
                "is_service": row.is_service,
                "product_count": 0 if row.is_service else counts.get(row.code, 0),
            }
            for row in gst_rows
        ],
        "gst_history": [
            {
                "name": row.name,
                "hsn": row.hsn,
                "rate": _num(row.rate),
                "effective_from": row.effective_from,
                "replaced_on": row.replaced_on,
            }
            for row in history
        ],
        "products": product_items,
        "discounts": [
            {
                "id": row.id,
                "brand_code": brand_by_id[row.brand_id].code,
                "kind": row.kind,
                "name": row.name,
                "mode": row.mode,
                "value": _num(row.value),
                "unit": row.unit,
                "applies_to": row.applies_to,
                "condition": row.condition,
                "get_count": row.get_count,
                "starts_on": row.starts_on,
                "ends_on": row.ends_on,
            }
            for row in discounts
        ],
        "versions": [
            {
                "brand_code": brand_by_id[row.brand_id].code,
                "version": row.version,
                "effective_on": row.effective_on,
                "file_name": row.file_name,
                "approved_by": row.approved_by,
                "current": row.id in current_ids,
                "months_old": round((today - row.effective_on).days / 30),
                "old": (today - row.effective_on).days > 180,
            }
            for row in versions
        ],
        "schemes": scheme_items,
        "services": [
            {
                "name": row.name,
                "unit": row.unit,
                "by_class": row.by_class,
                "flat_price": _num(row.flat_price),
                "hatch": _num(row.hatch),
                "sedan": _num(row.sedan),
                "muv": _num(row.muv),
                "suv": _num(row.suv),
            }
            for row in services
        ],
        "free_rule": {
            "min_tyres": free_rule.min_tyres,
            "follow_up_days": free_rule.follow_up_days,
            "services": list(free_rule.services),
        },
        "running_schemes": sum(1 for row in scheme_items if not row["closed"]),
        "price_changes": _price_changes(db, brands, versions, products, size_by_id) if see_cost else [],
        "message": message,
    }


def _scheme_item(row: Scheme, brand: CatalogueBrand, today: date, achieved: float = 0.0) -> dict:
    span = (row.ends_on - row.starts_on).days + 1
    elapsed = (min(today, row.ends_on + _one_day()) - row.starts_on).days
    elapsed = max(0, min(elapsed, span))
    days_left = max(0, (row.ends_on - today).days + 1)
    target = _num(row.target)
    hit = achieved >= target
    projected = (achieved / elapsed) * span if elapsed else 0.0
    basis = max(achieved, target)
    if row.benefit_type == "₹/tyre":
        if_hit = _num(row.benefit_value) * basis
        earned = _num(row.benefit_value) * achieved if hit else 0.0
    elif row.benefit_type == "%":
        if_hit = (_num(row.benefit_value) / 100) * basis
        earned = (_num(row.benefit_value) / 100) * achieved if hit else 0.0
    else:
        if_hit = 0.0
        earned = 0.0
    received = _num(row.received)
    return {
        "id": row.id,
        "brand_code": brand.code,
        "brand_name": brand.name,
        "name": row.name,
        "starts_on": row.starts_on,
        "ends_on": row.ends_on,
        "period": f"{_fmt(row.starts_on)} – {_fmt(row.ends_on)}",
        "period_kind": _period_kind(row.starts_on, row.ends_on),
        "target_type": row.target_type,
        "target": target,
        "benefit_type": row.benefit_type,
        "benefit_value": _num(row.benefit_value),
        "gift": row.gift,
        "last_year_achieved": _num(row.last_year_achieved),
        "last_year_target": 0.0,
        "received": received,
        "achieved": achieved,
        "progress": (achieved / target) if target else 0.0,
        "remaining": max(0.0, target - achieved),
        "days_left": days_left,
        "closed": days_left == 0,
        "hit": hit,
        "on_pace": (projected / target) if target else 0.0,
        "if_hit": if_hit,
        "earned": earned,
        "to_come": max(0.0, earned - received),
    }


def _one_day():
    return date.resolution


def _period_kind(starts_on: date, ends_on: date) -> str:
    if starts_on.month == 4 and starts_on.day == 1 and ends_on.month == 3 and ends_on.day == 31 and ends_on.year == starts_on.year + 1:
        return "year"
    return "quarter"


def _current_version(db: Session, workshop_id: int, brand_id: int) -> PriceVersion | None:
    today = workshop_today()
    rows = (
        db.query(PriceVersion)
        .filter(
            PriceVersion.dealer_setup_id == workshop_id,
            PriceVersion.brand_id == brand_id,
            PriceVersion.effective_on <= today,
        )
        .order_by(PriceVersion.version)
        .all()
    )
    return rows[-1] if rows else None


def _latest_version_number(db: Session, workshop_id: int, brand_id: int) -> int:
    latest = (
        db.query(PriceVersion.version)
        .filter(PriceVersion.dealer_setup_id == workshop_id, PriceVersion.brand_id == brand_id)
        .order_by(PriceVersion.version.desc())
        .first()
    )
    return int(latest[0]) if latest is not None else 0


def apply_due_prices(db: Session, workshop_id: int) -> None:
    """Copy the latest effective price-list lines onto the live product prices Billing reads."""
    today = workshop_today()
    brand_ids = [
        row.id
        for row in db.query(CatalogueBrand.id).filter(CatalogueBrand.dealer_setup_id == workshop_id).all()
    ]
    for brand_id in brand_ids:
        current = _current_version(db, workshop_id, brand_id)
        if current is None:
            continue
        lines = db.query(PriceVersionLine).filter(PriceVersionLine.version_id == current.id).all()
        if not lines:
            continue
        products = {
            row.id: row
            for row in db.query(Product).filter(Product.dealer_setup_id == workshop_id, Product.brand_id == brand_id)
        }
        for line in lines:
            product = products.get(line.product_id)
            if product is None:
                continue
            product.basic_dealer_price = line.basic_dealer_price
            product.invoice_price = line.invoice_price
            product.rsp_price = line.rsp_price
            product.mrp = line.mrp
            product.selling_price = line.selling_price
    db.flush()


def _remember_price(db: Session, version: PriceVersion, product: Product) -> None:
    line = (
        db.query(PriceVersionLine)
        .filter(PriceVersionLine.version_id == version.id, PriceVersionLine.product_id == product.id)
        .one_or_none()
    )
    if line is None:
        db.add(
            PriceVersionLine(
                version_id=version.id,
                product_id=product.id,
                basic_dealer_price=product.basic_dealer_price,
                invoice_price=product.invoice_price,
                rsp_price=product.rsp_price,
                mrp=product.mrp,
                selling_price=product.selling_price,
            )
        )
        return
    line.basic_dealer_price = product.basic_dealer_price
    line.invoice_price = product.invoice_price
    line.rsp_price = product.rsp_price
    line.mrp = product.mrp
    line.selling_price = product.selling_price


def _price_changes(
    db: Session,
    brands: list[CatalogueBrand],
    versions: list[PriceVersion],
    products: list[Product],
    size_by_id: dict[int, TyreSize],
) -> list[dict]:
    product_by_id = {row.id: row for row in products}
    changes = []
    for brand in brands:
        brand_versions = [row for row in versions if row.brand_id == brand.id and row.effective_on <= workshop_today()]
        if len(brand_versions) < 2:
            continue
        previous, current = brand_versions[-2], brand_versions[-1]
        old_lines = {
            row.product_id: row
            for row in db.query(PriceVersionLine).filter(PriceVersionLine.version_id == previous.id)
        }
        new_lines = {
            row.product_id: row
            for row in db.query(PriceVersionLine).filter(PriceVersionLine.version_id == current.id)
        }
        rows = []
        for product_id, new_line in new_lines.items():
            old_line = old_lines.get(product_id)
            product = product_by_id.get(product_id)
            if old_line is None or product is None:
                continue
            old_invoice = _num(old_line.invoice_price)
            new_invoice = _num(new_line.invoice_price)
            rows.append(
                {
                    "size": size_by_id[product.size_id].label,
                    "pattern": product.pattern,
                    "old_invoice": old_invoice,
                    "new_invoice": new_invoice,
                    "change_pct": (new_invoice / old_invoice - 1) if old_invoice and new_invoice is not None else 0.0,
                    "old_rsp": _num(old_line.rsp_price),
                    "new_rsp": _num(new_line.rsp_price),
                }
            )
        if rows:
            changes.append(
                {
                    "brand_code": brand.code,
                    "from_version": previous.version,
                    "to_version": current.version,
                    "effective_on": current.effective_on,
                    "rows": rows,
                }
            )
    return changes


def read_catalogue(db: Session, actor: User) -> dict:
    return _catalogue(db, actor)


def create_product(db: Session, actor: User, payload: ProductCreate) -> dict:
    workshop_id = _lock(db)
    ensure_catalogue(db, workshop_id)
    body = payload.cleaned()
    if body.speed_rating not in SPEED_RATINGS:
        raise AuthFailure(422, "Choose a speed rating: Q, R, S, T, H, V or W.")
    if not body.size:
        raise AuthFailure(422, "Enter a size, for example 185/65 R15.")
    if not body.pattern or body.load_index <= 0:
        raise AuthFailure(422, _FILL)
    basic = _listed_price(body.basic_dealer_price)
    invoice = _listed_price(body.invoice)
    rsp = _listed_price(body.rsp)
    mrp = _listed_price(body.mrp)
    selling = _listed_price(body.selling)
    brand = _brand(db, workshop_id, body.brand_code)
    gst = (
        db.query(GstCategory)
        .filter(GstCategory.dealer_setup_id == workshop_id, GstCategory.code == body.gst_code)
        .one_or_none()
    )
    if gst is None:
        raise AuthFailure(422, "Choose a GST category.")
    if gst.is_service:
        raise AuthFailure(422, "Services are billed on their own lines, not as a product.")
    size = (
        db.query(TyreSize)
        .filter(TyreSize.dealer_setup_id == workshop_id, TyreSize.label == body.size)
        .one_or_none()
    )
    if size is None:
        size = TyreSize(
            dealer_setup_id=workshop_id,
            label=body.size,
            required_load=body.load_index,
            required_speed=body.speed_rating,
        )
        db.add(size)
        db.flush()
    pattern_key = body.pattern.casefold()
    existing = (
        db.query(Product.id)
        .filter(
            Product.dealer_setup_id == workshop_id,
            Product.brand_id == brand.id,
            Product.size_id == size.id,
            Product.pattern_key == pattern_key,
        )
        .first()
    )
    if existing is not None:
        raise AuthFailure(409, _DUPLICATE)
    if body.sku:
        taken = (
            db.query(Product.id)
            .filter(Product.dealer_setup_id == workshop_id, Product.sku == body.sku)
            .first()
        )
        if taken is not None:
            raise AuthFailure(409, "That source SKU is already used.")
    product = Product(
        dealer_setup_id=workshop_id,
        brand_id=brand.id,
        size_id=size.id,
        pattern=body.pattern,
        pattern_key=pattern_key,
        load_index=body.load_index,
        speed_rating=body.speed_rating,
        gst_code=gst.code,
        sku=body.sku,
        hsn=body.hsn or gst.hsn,
        extra_load=bool(body.extra_load),
        basic_dealer_price=basic,
        invoice_price=invoice,
        rsp_price=rsp,
        mrp=mrp,
        selling_price=selling,
        incentive=Decimal("0"),
        incentive_on_bill=False,
        added_by_shop=True,
    )
    db.add(product)
    if (
        db.query(PriceVersion.id)
        .filter(PriceVersion.dealer_setup_id == workshop_id, PriceVersion.brand_id == brand.id)
        .first()
        is None
    ):
        db.add(
            PriceVersion(
                dealer_setup_id=workshop_id,
                brand_id=brand.id,
                version=1,
                effective_on=workshop_today(),
                file_name="Entered in the shop",
                approved_by=actor.name,
            )
        )
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AuthFailure(409, _DUPLICATE) from exc
    version = _current_version(db, workshop_id, brand.id)
    if version is not None:
        _remember_price(db, version, product)
    _record(
        db,
        workshop_id,
        "product.created",
        f"Added {brand.name} {body.pattern} {body.size}",
        actor_id=actor.id,
        subject_id=None,
    )
    return _catalogue(
        db,
        actor,
        f"Added {brand.name} {body.pattern} {body.size}. It now shows in the Price grid and Billing.",
    )


def update_prices(db: Session, actor: User, product_id: int, payload: PriceUpdate) -> dict:
    workshop_id = _lock(db)
    product = db.query(Product).filter(Product.id == product_id, Product.dealer_setup_id == workshop_id).one_or_none()
    if product is None:
        raise AuthFailure(404, "That product was not found.")
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise AuthFailure(422, "Nothing to save.")
    for field, column in (
        ("basic_dealer_price", "basic_dealer_price"),
        ("invoice", "invoice_price"),
        ("rsp", "rsp_price"),
        ("mrp", "mrp"),
        ("selling", "selling_price"),
        ("incentive", "incentive"),
    ):
        if field in changes:
            amount = changes[field]
            if amount is None or amount < 0:
                raise AuthFailure(422, "Enter a price of 0 or more.")
            setattr(product, column, _money(amount))
    if "incentive_on_bill" in changes and changes["incentive_on_bill"] is not None:
        product.incentive_on_bill = bool(changes["incentive_on_bill"])
    version = _current_version(db, workshop_id, product.brand_id)
    if version is not None:
        _remember_price(db, version, product)
    _record(db, workshop_id, "product.prices_updated", f"Updated prices for product {product.id}", actor_id=actor.id, subject_id=None)
    return _catalogue(db, actor, "Saved. The price grid is updated.")


def save_price_list(db: Session, actor: User, brand_code: str, payload: PriceListSave) -> dict:
    workshop_id = _lock(db)
    ensure_catalogue(db, workshop_id)
    if not payload.rows:
        raise AuthFailure(422, "Add at least one price before saving the list.")
    brand = _brand(db, workshop_id, brand_code.strip())
    current = _current_version(db, workshop_id, brand.id)
    products = {
        row.id: row
        for row in db.query(Product).filter(Product.dealer_setup_id == workshop_id, Product.brand_id == brand.id)
    }
    prepared = []
    seen: set[int] = set()
    for item in payload.rows:
        if item.product_id in seen:
            raise AuthFailure(422, "Each product can appear once on the price list.")
        seen.add(item.product_id)
        product = products.get(item.product_id)
        if product is None:
            raise AuthFailure(404, "That product was not found.")
        sent = item.model_fields_set
        invoice = _listed_price(item.invoice) if "invoice" in sent else product.invoice_price
        rsp = _listed_price(item.rsp) if "rsp" in sent else product.rsp_price
        selling = _listed_price(item.selling) if "selling" in sent else product.selling_price
        basic = _listed_price(item.basic_dealer_price) if "basic_dealer_price" in sent else product.basic_dealer_price
        mrp = _listed_price(item.mrp) if "mrp" in sent else product.mrp
        prepared.append((product, basic, invoice, rsp, mrp, selling))
    if seen != set(products):
        raise AuthFailure(422, "Save every product on this brand’s price list.")
    unchanged = all(
        product.basic_dealer_price == basic
        and product.invoice_price == invoice
        and product.rsp_price == rsp
        and product.mrp == mrp
        and product.selling_price == selling
        for product, basic, invoice, rsp, mrp, selling in prepared
    ) and len(prepared) == len(products)
    applies_now = payload.effective_on <= workshop_today()
    if unchanged and current is not None and applies_now:
        raise AuthFailure(409, "This price list is already saved.")
    if current is not None:
        for product in products.values():
            _remember_price(db, current, product)
        db.flush()
    next_version = _latest_version_number(db, workshop_id, brand.id) + 1
    version = PriceVersion(
        dealer_setup_id=workshop_id,
        brand_id=brand.id,
        version=next_version,
        effective_on=payload.effective_on,
        file_name=(payload.file_name or "Entered in the shop").strip()[:160] or "Entered in the shop",
        approved_by=actor.name,
    )
    db.add(version)
    db.flush()
    for product, basic, invoice, rsp, mrp, selling in prepared:
        if applies_now:
            product.basic_dealer_price = basic
            product.invoice_price = invoice
            product.rsp_price = rsp
            product.mrp = mrp
            product.selling_price = selling
        db.add(
            PriceVersionLine(
                version_id=version.id,
                product_id=product.id,
                basic_dealer_price=basic,
                invoice_price=invoice,
                rsp_price=rsp,
                mrp=mrp,
                selling_price=selling,
            )
        )
    _record(db, workshop_id, "product.prices_updated", f"Saved {brand.name} price list v{next_version}", actor_id=actor.id, subject_id=None)
    if applies_now:
        return _catalogue(db, actor, f"Saved {brand.name} price list v{next_version}. The price grid is updated.")
    return _catalogue(db, actor, f"Saved {brand.name} price list v{next_version}. Prices change on the effective date.")


def update_discounts(db: Session, actor: User, brand_code: str, payload: DiscountListWrite) -> dict:
    workshop_id = _lock(db)
    ensure_catalogue(db, workshop_id)
    brand = _brand(db, workshop_id, brand_code.strip())
    rows = (
        db.query(BrandDiscount)
        .filter(BrandDiscount.dealer_setup_id == workshop_id, BrandDiscount.brand_id == brand.id, BrandDiscount.kind != "pd")
        .all()
    )
    by_id = {row.id: row for row in rows}
    if not payload.rows or {item.id for item in payload.rows} != set(by_id):
        raise AuthFailure(422, "Save the whole discount list for this brand.")
    for item in payload.rows:
        row = by_id[item.id]
        row.mode = item.mode
        row.value = _money(item.value)
        row.applies_to = item.applies_to
        row.get_count = item.get_count
    _record(db, workshop_id, "product.discounts_updated", f"Updated {brand.name} discounts", actor_id=actor.id, subject_id=None)
    return _catalogue(db, actor, "Saved. The price grid is updated.")


def add_product_discount(db: Session, actor: User, payload: ProductDiscountCreate) -> dict:
    workshop_id = _lock(db)
    ensure_catalogue(db, workshop_id)
    if payload.amount <= 0:
        raise AuthFailure(422, _AMOUNT)
    if payload.starts_on and payload.ends_on and payload.ends_on < payload.starts_on:
        raise AuthFailure(422, "The end date is before the start date.")
    brand = _brand(db, workshop_id, payload.brand_code.strip())
    applies_to = payload.applies_to.strip()
    if applies_to.startswith("sku:"):
        try:
            product_id = int(applies_to[4:])
        except ValueError as exc:
            raise AuthFailure(422, "Choose a product.") from exc
        product = (
            db.query(Product)
            .filter(Product.id == product_id, Product.dealer_setup_id == workshop_id, Product.brand_id == brand.id)
            .one_or_none()
        )
        if product is None:
            raise AuthFailure(422, "Choose a product.")
        applies_to = f"sku:{product.id}"
    elif applies_to not in _GROUPS:
        raise AuthFailure(422, "Choose a product or a size group.")
    db.add(
        BrandDiscount(
            dealer_setup_id=workshop_id,
            brand_id=brand.id,
            kind="pd",
            name=payload.name.strip() or "Product discount",
            mode="on" if payload.mode == "On bill" else "after",
            value=_money(payload.amount),
            unit=payload.unit,
            applies_to=applies_to,
            condition="",
            get_count=1,
            starts_on=payload.starts_on,
            ends_on=payload.ends_on,
        )
    )
    _record(db, workshop_id, "product.discounts_updated", f"Added a {brand.name} product discount", actor_id=actor.id, subject_id=None)
    return _catalogue(db, actor, "Product discount added. The price grid is updated.")


def update_product_discount(db: Session, actor: User, discount_id: int, payload: ProductDiscountUpdate) -> dict:
    workshop_id = _lock(db)
    row = (
        db.query(BrandDiscount)
        .filter(
            BrandDiscount.id == discount_id,
            BrandDiscount.dealer_setup_id == workshop_id,
            BrandDiscount.kind == "pd",
        )
        .one_or_none()
    )
    if row is None:
        raise AuthFailure(404, "That discount was not found.")
    if payload.amount is not None:
        if payload.amount <= 0:
            raise AuthFailure(422, _AMOUNT)
        row.value = _money(payload.amount)
    if payload.mode is not None:
        row.mode = "on" if payload.mode == "On bill" else "after"
    if payload.name is not None and payload.name.strip():
        row.name = payload.name.strip()
    if payload.applies_to is not None:
        applies_to = payload.applies_to.strip()
        if applies_to.startswith("sku:"):
            try:
                product_id = int(applies_to[4:])
            except ValueError as exc:
                raise AuthFailure(422, "Choose a product.") from exc
            product = (
                db.query(Product)
                .filter(Product.id == product_id, Product.dealer_setup_id == workshop_id, Product.brand_id == row.brand_id)
                .one_or_none()
            )
            if product is None:
                raise AuthFailure(422, "Choose a product.")
            applies_to = f"sku:{product.id}"
        elif applies_to not in _GROUPS:
            raise AuthFailure(422, "Choose a product or a size group.")
        row.applies_to = applies_to
    _record(db, workshop_id, "product.discounts_updated", "Updated a product discount", actor_id=actor.id, subject_id=None)
    return _catalogue(db, actor, "Saved. The price grid is updated.")


def remove_product_discount(db: Session, actor: User, discount_id: int) -> dict:
    workshop_id = _lock(db)
    row = (
        db.query(BrandDiscount)
        .filter(
            BrandDiscount.id == discount_id,
            BrandDiscount.dealer_setup_id == workshop_id,
            BrandDiscount.kind == "pd",
        )
        .one_or_none()
    )
    if row is None:
        raise AuthFailure(404, "That discount was not found.")
    db.delete(row)
    _record(db, workshop_id, "product.discounts_updated", "Removed a product discount", actor_id=actor.id, subject_id=None)
    return _catalogue(db, actor, "Saved. The price grid is updated.")


def create_scheme(db: Session, actor: User, payload: SchemeCreate) -> dict:
    workshop_id = _lock(db)
    ensure_catalogue(db, workshop_id)
    if payload.target is None or payload.target <= 0 or payload.starts_on is None or payload.ends_on is None:
        raise AuthFailure(422, _SCHEME)
    if payload.ends_on < payload.starts_on:
        raise AuthFailure(422, "The end date is before the start date.")
    brand = _brand(db, workshop_id, payload.brand_code.strip())
    scheme_name = payload.name.strip() or f"{brand.name} scheme"
    duplicate = (
        db.query(Scheme.id)
        .filter(
            Scheme.dealer_setup_id == workshop_id,
            Scheme.brand_id == brand.id,
            Scheme.name == scheme_name,
            Scheme.starts_on == payload.starts_on,
            Scheme.ends_on == payload.ends_on,
            Scheme.target == _money(payload.target),
        )
        .first()
    )
    if duplicate is not None:
        raise AuthFailure(409, "This scheme is already saved.")
    benefit_type = {"₹ per tyre": "₹/tyre", "% of value": "%", "Gift only": "gift"}[payload.benefit]
    benefit_value = Decimal("0") if payload.benefit == "Gift only" else _money(payload.benefit_value)
    db.add(
        Scheme(
            dealer_setup_id=workshop_id,
            brand_id=brand.id,
            name=scheme_name,
            starts_on=payload.starts_on,
            ends_on=payload.ends_on,
            target_type="Tyres" if payload.target_type == "Tyres" else "Value",
            target=_money(payload.target),
            benefit_type=benefit_type,
            benefit_value=benefit_value,
            gift=payload.gift.strip(),
            last_year_achieved=_money(payload.last_year_achieved),
            received=Decimal("0"),
        )
    )
    _record(db, workshop_id, "product.scheme_created", f"Saved a {brand.name} scheme", actor_id=actor.id, subject_id=None)
    return _catalogue(db, actor, "Scheme saved. Progress tracks from inward.")


def update_gst(db: Session, actor: User, code: str, payload: GstRateUpdate) -> dict:
    workshop_id = _lock(db)
    ensure_catalogue(db, workshop_id)
    hsn = payload.hsn.strip()
    if payload.rate < 0 or payload.rate > 40 or not hsn:
        raise AuthFailure(422, _GST)
    row = (
        db.query(GstCategory)
        .filter(GstCategory.dealer_setup_id == workshop_id, GstCategory.code == code)
        .one_or_none()
    )
    if row is None:
        raise AuthFailure(404, "That GST category was not found.")
    effective = payload.effective_from.strip() or _fmt(workshop_today())
    rate = _money(payload.rate)
    changed = rate != row.rate or hsn != row.hsn or effective != row.effective_from
    if changed:
        db.add(
            GstRateHistory(
                category_id=row.id,
                name=row.name,
                hsn=row.hsn,
                rate=row.rate,
                effective_from=row.effective_from,
                replaced_on=workshop_today(),
            )
        )
        row.rate = rate
        row.hsn = hsn
        row.effective_from = effective
        _record(db, workshop_id, "product.gst_updated", f"{row.name}: GST { _num(rate) }%", actor_id=actor.id, subject_id=None)
    message = None
    if changed:
        shown = _num(rate)
        rate_text = str(int(shown)) if shown == int(shown) else str(shown)
        message = f"{row.name}: GST {rate_text}% from {row.effective_from}. New bills use it; old bills keep their rate."
    return _catalogue(db, actor, message)


_IMPORT_REQUIRED = (
    "brand_code",
    "size",
    "pattern",
    "load_index",
    "speed_rating",
    "gst_code",
)
_IMPORT_ALIASES = {
    "brand": "brand_code",
    "invoice_price": "invoice",
    "selling_price": "selling",
    "basic": "basic_dealer_price",
    "dealer_price": "basic_dealer_price",
    "basic/dealer_price": "basic_dealer_price",
    "extra_load": "xl",
}
_IMPORT_FIELDS = (
    "brand_code",
    "size",
    "pattern",
    "load_index",
    "speed_rating",
    "gst_code",
    "sku",
    "basic_dealer_price",
    "rsp",
    "mrp",
    "invoice",
    "selling",
    "hsn",
    "gst_rate",
    "xl",
)


def preview_product_import(db: Session, actor: User, content: bytes) -> dict:
    workshop_id = actor.dealer_setup_id
    ensure_catalogue(db, workshop_id)
    return _import_preview(db, workshop_id, content)


def confirm_product_import(db: Session, actor: User, content: bytes) -> dict:
    workshop_id = _lock(db)
    ensure_catalogue(db, workshop_id)
    preview = _import_preview(db, workshop_id, content)
    if preview["errors"]:
        raise AuthFailure(422, "Fix the import rows before confirming.")
    if not preview["ready"] and not preview["updates"]:
        raise AuthFailure(422, "There are no products to import.")
    for row in preview["ready"]:
        create_product(db, actor, _import_payload(row))
    for row in preview["updates"]:
        _apply_import_update(db, actor, workshop_id, row)
    parts = []
    if preview["ready"]:
        parts.append(f"Imported {len(preview['ready'])} products")
    if preview["updates"]:
        parts.append(f"updated {len(preview['updates'])} existing products")
    return _catalogue(db, actor, ". ".join(parts) + ".")


def _import_preview(db: Session, workshop_id: int, content: bytes) -> dict:
    import csv
    from io import StringIO

    if not content or len(content) > 1_000_000:
        raise AuthFailure(422, "Upload a CSV file smaller than 1 MB.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AuthFailure(422, "The product file must be UTF-8 CSV.") from exc
    reader = csv.DictReader(StringIO(text))
    if reader.fieldnames is None:
        raise AuthFailure(422, "Use the columns brand_code, size, pattern, load_index, speed_rating, gst_code, sku, basic_dealer_price, rsp, mrp, invoice, selling, hsn, gst_rate, xl.")
    headers = [_import_header(name) for name in reader.fieldnames]
    missing = [name for name in _IMPORT_REQUIRED if name not in headers]
    if missing:
        raise AuthFailure(422, "Use the columns brand_code, size, pattern, load_index, speed_rating and gst_code. SKU, prices, HSN, GST and XL are optional.")
    brands = {
        row.code: row
        for row in db.query(CatalogueBrand).filter(CatalogueBrand.dealer_setup_id == workshop_id)
    }
    brand_names = {row.name.casefold(): row.code for row in brands.values()}
    gst_rows = {
        row.code: row
        for row in db.query(GstCategory).filter(GstCategory.dealer_setup_id == workshop_id, GstCategory.is_service.is_(False))
    }
    existing_identity: dict[tuple[str, str, str], Product] = {}
    existing_sku: dict[str, Product] = {}
    for product in db.query(Product).filter(Product.dealer_setup_id == workshop_id):
        brand = db.get(CatalogueBrand, product.brand_id)
        size = db.get(TyreSize, product.size_id)
        if brand is not None and size is not None:
            existing_identity[(brand.code, size.label.casefold(), product.pattern_key)] = product
        if product.sku:
            existing_sku[product.sku] = product
    ready = []
    updates = []
    duplicates = []
    errors = []
    seen_identity: set[tuple[str, str, str]] = set()
    seen_sku: set[str] = set()
    for index, raw in enumerate(reader, start=2):
        row = {key: "" for key in _IMPORT_FIELDS}
        present = set()
        for name, value in raw.items():
            key = _import_header(name or "")
            if key in row:
                row[key] = (value or "").strip()
                present.add(key)
        row["present"] = sorted(present)
        brand_code = row["brand_code"] if row["brand_code"] in brands else brand_names.get(row["brand_code"].casefold(), row["brand_code"])
        row["brand_code"] = brand_code
        problem = _import_row_error(row, set(brands), gst_rows)
        identity = (row["brand_code"], row["size"].casefold(), row["pattern"].casefold())
        sku = row["sku"]
        if problem:
            errors.append({"line": index, "error": problem, **row})
        elif sku and sku in seen_sku:
            errors.append({"line": index, "error": "This source SKU is repeated in the file.", **row})
        elif identity in seen_identity:
            errors.append({"line": index, "error": "This product identity is repeated in the file.", **row})
        else:
            matched = existing_sku.get(sku) if sku else None
            identity_match = existing_identity.get(identity)
            if matched is not None and identity_match is not None and matched.id != identity_match.id:
                errors.append({"line": index, "error": "This source SKU belongs to a different product.", **row})
            elif matched is not None and identity_match is None and _product_identity(db, matched) != identity:
                errors.append({"line": index, "error": "That source SKU is already used.", **row})
            elif identity_match is not None and sku and identity_match.sku and identity_match.sku != sku:
                errors.append({"line": index, "error": "This product already has a different source SKU.", **row})
            elif identity_match is not None or matched is not None:
                product = identity_match or matched
                assert product is not None
                if sku:
                    seen_sku.add(sku)
                seen_identity.add(identity)
                updates.append(_import_ready_row(index, row))
                duplicates.append({"line": index, "error": "This product is already in the catalogue.", "product_id": product.id, **row})
            else:
                if sku:
                    seen_sku.add(sku)
                seen_identity.add(identity)
                ready.append(_import_ready_row(index, row))
        if index > 501:
            raise AuthFailure(422, "Import at most 500 products at a time.")
    return {"ready": ready, "updates": updates, "duplicates": duplicates, "errors": errors}


def _import_header(name: str) -> str:
    key = name.strip().lower().replace(" ", "_")
    return _IMPORT_ALIASES.get(key, key)


def _import_ready_row(index: int, row: dict) -> dict:
    return {
        "line": index,
        **row,
        "load_index": int(row["load_index"]),
        "basic_dealer_price": _import_price(row["basic_dealer_price"]),
        "invoice": _import_price(row["invoice"]),
        "rsp": _import_price(row["rsp"]),
        "mrp": _import_price(row["mrp"]),
        "selling": _import_price(row["selling"]),
        "extra_load": _import_xl(row["xl"]),
        "present": row.get("present", []),
    }


def _import_payload(row: dict) -> ProductCreate:
    return ProductCreate(
        brand_code=row["brand_code"],
        size=row["size"],
        pattern=row["pattern"],
        load_index=row["load_index"],
        speed_rating=row["speed_rating"],
        gst_code=row["gst_code"],
        sku=row["sku"] or None,
        hsn=row["hsn"] or None,
        extra_load=bool(row["extra_load"]),
        basic_dealer_price=row["basic_dealer_price"],
        invoice=row["invoice"],
        rsp=row["rsp"],
        mrp=row["mrp"],
        selling=row["selling"],
    )


def _apply_import_update(db: Session, actor: User, workshop_id: int, row: dict) -> None:
    product = None
    if row["sku"]:
        product = (
            db.query(Product)
            .filter(Product.dealer_setup_id == workshop_id, Product.sku == row["sku"])
            .one_or_none()
        )
    if product is None:
        brand = _brand(db, workshop_id, row["brand_code"])
        size = (
            db.query(TyreSize)
            .filter(TyreSize.dealer_setup_id == workshop_id, TyreSize.label == " ".join(row["size"].split()))
            .one_or_none()
        )
        if size is not None:
            product = (
                db.query(Product)
                .filter(
                    Product.dealer_setup_id == workshop_id,
                    Product.brand_id == brand.id,
                    Product.size_id == size.id,
                    Product.pattern_key == row["pattern"].casefold(),
                )
                .one_or_none()
            )
    if product is None:
        raise AuthFailure(409, "That product could not be matched for update.")
    product_id = product.id
    present = set(row.get("present") or [])
    if "sku" in present and row["sku"]:
        product.sku = row["sku"]
    if "hsn" in present and row["hsn"]:
        product.hsn = row["hsn"]
    if "xl" in present:
        product.extra_load = bool(row["extra_load"])
    product.gst_code = row["gst_code"]
    product.load_index = row["load_index"]
    product.speed_rating = row["speed_rating"]
    if "basic_dealer_price" in present:
        product.basic_dealer_price = _listed_price(row["basic_dealer_price"])
    if "invoice" in present:
        product.invoice_price = _listed_price(row["invoice"])
    if "rsp" in present:
        product.rsp_price = _listed_price(row["rsp"])
    if "mrp" in present:
        product.mrp = _listed_price(row["mrp"])
    if "selling" in present:
        product.selling_price = _listed_price(row["selling"])
    db.flush()
    assert product.id == product_id
    version = _current_version(db, workshop_id, product.brand_id)
    if version is not None:
        _remember_price(db, version, product)
    _record(db, workshop_id, "product.prices_updated", f"Updated product {product_id} from the product file", actor_id=actor.id, subject_id=None)


def _product_identity(db: Session, product: Product) -> tuple[str, str, str]:
    brand = db.get(CatalogueBrand, product.brand_id)
    size = db.get(TyreSize, product.size_id)
    return (
        brand.code if brand is not None else "",
        size.label.casefold() if size is not None else "",
        product.pattern_key,
    )


def _import_price(value: str) -> Decimal | None:
    if not value:
        return None
    return Decimal(value)


def _import_xl(value: str) -> bool:
    return value.casefold() in {"1", "true", "yes", "y", "xl"}


def _import_row_error(row: dict, brands: set[str], gst_rows: dict) -> str | None:
    if row["brand_code"] not in brands:
        return "Choose a brand from the catalogue."
    gst = gst_rows.get(row["gst_code"])
    if gst is None:
        return "Choose a GST category."
    if row["speed_rating"] not in SPEED_RATINGS:
        return "Choose a speed rating."
    if not row["size"] or not row["pattern"]:
        return "Enter the size and pattern."
    if row["sku"] and len(row["sku"]) > 32:
        return "Enter a source SKU of 32 characters or fewer."
    try:
        if int(row["load_index"]) <= 0:
            return "Enter a load index."
        if row["gst_rate"]:
            if Decimal(row["gst_rate"]) != gst.rate:
                return "GST rate does not match the GST category."
        for key in ("basic_dealer_price", "invoice", "rsp", "mrp", "selling"):
            if row[key] and Decimal(row[key]) <= 0:
                return "Enter prices above 0, or leave them blank."
    except Exception:
        return "Enter a whole load index and valid prices."
    return None


def update_services(db: Session, actor: User, payload: ServicesUpdate) -> dict:
    workshop_id = _lock(db)
    ensure_catalogue(db, workshop_id)
    rows = db.query(ServicePrice).filter(ServicePrice.dealer_setup_id == workshop_id).all()
    by_name = {row.name: row for row in rows}
    if {item.name for item in payload.services} != set(by_name):
        raise AuthFailure(422, "Save the whole service price list.")
    for item in payload.services:
        row = by_name[item.name]
        row.flat_price = _money(item.flat_price)
        row.hatch = _money(item.hatch)
        row.sedan = _money(item.sedan)
        row.muv = _money(item.muv)
        row.suv = _money(item.suv)
    unknown = [name for name in payload.free_rule.services if name not in by_name]
    if unknown:
        raise AuthFailure(422, "Choose a service from the price list.")
    rule = db.query(FreeServiceRule).filter(FreeServiceRule.dealer_setup_id == workshop_id).one()
    rule.min_tyres = payload.free_rule.min_tyres
    rule.follow_up_days = payload.free_rule.follow_up_days
    rule.services = list(dict.fromkeys(payload.free_rule.services))
    _record(db, workshop_id, "product.services_updated", "Updated service prices", actor_id=actor.id, subject_id=None)
    return _catalogue(db, actor, "Service prices saved. New bills use them; old bills keep their price.")
