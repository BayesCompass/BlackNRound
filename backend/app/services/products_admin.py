"""Product catalogue, prices, discounts, schemes, GST rates, and service rates.

The first read creates the statutory GST categories, the eight brand names,
zero-value discount rows, and the built-in service price list. It does not
copy sample tyres, sample discount percentages, schemes, vehicles, or stock.

Stock lots are not created here. Quantity on the price grid stays 0 until
Inward stores lots against products.id and locations.id.
"""

from __future__ import annotations

from datetime import date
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
    Product,
    Scheme,
    ServicePrice,
    TyreSize,
)
from app.schemas.products import (
    DiscountListWrite,
    GstRateUpdate,
    PriceUpdate,
    ProductCreate,
    ProductDiscountCreate,
    SchemeCreate,
    ServicesUpdate,
)
from app.services.auth import _record, _workshop_id
from app.services.inventory import purchase_measure, unsold_by_product
from app.services.product_cost import below_rating, landing_cost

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


def _lock(db: Session) -> int:
    return _workshop_id(db, lock=True)


def _money(value: Decimal | float | int) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


def _num(value: Decimal | float | int) -> float:
    return float(value)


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
    if db.query(CatalogueBrand.id).filter(CatalogueBrand.dealer_setup_id == workshop_id).first() is None:
        for code, name, color in BRANDS:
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
    caps = capabilities_for(actor.role)
    see_cost = bool(caps["see_cost"])
    today = date.today()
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
            "hsn": gst.hsn,
            "gst_rate": rate,
            "selling": selling,
            "mrp_incl": round(rsp * (1 + rate / 100)),
            "selling_incl": round(selling * (1 + rate / 100)),
            "added_by_shop": product.added_by_shop,
            "stock": stock.get(product.id, 0),
            "sold_90": 0,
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
            item["rsp"] = rsp
            item["incentive"] = _num(product.incentive)
            item["incentive_on_bill"] = product.incentive_on_bill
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
    if not body.pattern or body.load_index <= 0 or body.invoice <= 0 or body.rsp <= 0 or body.selling <= 0:
        raise AuthFailure(422, _FILL)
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
    product = Product(
        dealer_setup_id=workshop_id,
        brand_id=brand.id,
        size_id=size.id,
        pattern=body.pattern,
        pattern_key=pattern_key,
        load_index=body.load_index,
        speed_rating=body.speed_rating,
        gst_code=gst.code,
        invoice_price=_money(body.invoice),
        rsp_price=_money(body.rsp),
        selling_price=_money(body.selling),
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
                effective_on=date.today(),
                file_name="Entered in the shop",
                approved_by=actor.name,
            )
        )
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AuthFailure(409, _DUPLICATE) from exc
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
    for field, column in (("invoice", "invoice_price"), ("rsp", "rsp_price"), ("selling", "selling_price"), ("incentive", "incentive")):
        if field in changes:
            amount = changes[field]
            if amount is None or amount < 0:
                raise AuthFailure(422, "Enter a price of 0 or more.")
            setattr(product, column, _money(amount))
    if "incentive_on_bill" in changes and changes["incentive_on_bill"] is not None:
        product.incentive_on_bill = bool(changes["incentive_on_bill"])
    _record(db, workshop_id, "product.prices_updated", f"Updated prices for product {product.id}", actor_id=actor.id, subject_id=None)
    return _catalogue(db, actor, "Saved. The price grid is updated.")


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
    benefit_type = {"₹ per tyre": "₹/tyre", "% of value": "%", "Gift only": "gift"}[payload.benefit]
    benefit_value = Decimal("0") if payload.benefit == "Gift only" else _money(payload.benefit_value)
    db.add(
        Scheme(
            dealer_setup_id=workshop_id,
            brand_id=brand.id,
            name=payload.name.strip() or f"{brand.name} scheme",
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
    effective = payload.effective_from.strip() or _fmt(date.today())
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
                replaced_on=date.today(),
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
