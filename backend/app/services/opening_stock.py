"""Opening stock for one store or godown. Lots are added; selling prices stay on the catalogue."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.errors import AuthFailure
from app.models.access import Location, User
from app.models.inventory import StockLot
from app.models.orders import OpeningStockSubmission
from app.models.products import BrandDiscount, CatalogueBrand, Product, TyreSize
from app.schemas.orders import OpeningStockIn
from app.services.auth import _record, _workshop_id
from app.services.inventory import money, post_opening_stock, stock_valuation, unsold_at_location
from app.services.product_cost import landing_cost
from app.services.products_admin import apply_due_prices, ensure_catalogue
from app.utils.dates import workshop_today


def read_opening_stock(db: Session, actor: User, location_id: int) -> dict:
    workshop_id = actor.dealer_setup_id
    location = _location(db, workshop_id, location_id)
    ensure_catalogue(db, workshop_id)
    apply_due_prices(db, workshop_id)
    return _sheet(db, workshop_id, location, message=None)


def save_opening_stock(db: Session, actor: User, location_id: int, payload: OpeningStockIn) -> dict:
    workshop_id = _workshop_id(db, lock=True)
    location = _location(db, workshop_id, location_id)
    key = payload.idempotency_key.strip()
    if not key:
        raise AuthFailure(422, "The opening-stock save needs a submission key.")
    existing = (
        db.query(OpeningStockSubmission)
        .filter(
            OpeningStockSubmission.dealer_setup_id == workshop_id,
            OpeningStockSubmission.idempotency_key == key,
        )
        .one_or_none()
    )
    if existing is not None:
        if existing.location_id != location.id:
            raise AuthFailure(409, "That opening-stock save was already used for another location.")
        sheet = _sheet(db, workshop_id, location, message=_saved_message(location.name, existing.quantity, existing.value))
        sheet["replayed"] = True
        return sheet

    ensure_catalogue(db, workshop_id)
    apply_due_prices(db, workshop_id)
    today = workshop_today()
    prepared: list[tuple[Product, str, int, Decimal, str]] = []
    for line in payload.lines:
        if line.quantity < 0:
            raise AuthFailure(422, "Opening quantity cannot be negative.")
        if line.quantity == 0:
            continue
        if line.unit_cost is None:
            raise AuthFailure(422, "Enter the cost price for every quantity you add.")
        if line.unit_cost < 0:
            raise AuthFailure(422, "Cost price cannot be negative.")
        product = (
            db.query(Product)
            .filter(Product.id == line.product_id, Product.dealer_setup_id == workshop_id)
            .one_or_none()
        )
        if product is None:
            raise AuthFailure(404, "That product was not found.")
        size = db.get(TyreSize, product.size_id)
        prepared.append((product, size.label if size is not None else "", line.quantity, money(line.unit_cost), line.dot))
    if not prepared:
        raise AuthFailure(422, "Type a quantity against at least one size.")

    quantity = 0
    value = Decimal("0")
    selling_before = {product.id: product.selling_price for product, _size, _qty, _cost, _dot in prepared}
    for product, size, qty, cost, dot in prepared:
        post_opening_stock(
            db,
            workshop_id=workshop_id,
            product=product,
            location_id=location.id,
            quantity=qty,
            unit_cost=cost,
            dot=dot,
            received_on=today,
            actor_id=actor.id,
            size=size,
        )
        quantity += qty
        value += money(cost * qty)
        if product.selling_price != selling_before[product.id]:
            raise AuthFailure(409, "Opening stock cannot change the catalogue selling price.")
    value = money(value)
    db.add(
        OpeningStockSubmission(
            dealer_setup_id=workshop_id,
            location_id=location.id,
            idempotency_key=key,
            quantity=quantity,
            value=value,
        )
    )
    try:
        db.flush()
    except IntegrityError as exc:
        raise AuthFailure(409, "That opening-stock save was already recorded.") from exc
    _record(
        db,
        workshop_id,
        "opening.posted",
        f"Opening stock for {location.name}: {quantity} tyres",
        actor_id=actor.id,
        subject_id=None,
    )
    return _sheet(db, workshop_id, location, message=_saved_message(location.name, quantity, value))


def _location(db: Session, workshop_id: int, location_id: int) -> Location:
    location = db.get(Location, location_id)
    if location is None or location.dealer_setup_id != workshop_id or not location.is_active:
        raise AuthFailure(404, "That location was not found.")
    return location


def _sheet(db: Session, workshop_id: int, location: Location, message: str | None) -> dict:
    brands = {
        row.id: row
        for row in db.query(CatalogueBrand)
        .filter(CatalogueBrand.dealer_setup_id == workshop_id)
        .order_by(CatalogueBrand.id)
    }
    sizes = {row.id: row for row in db.query(TyreSize).filter(TyreSize.dealer_setup_id == workshop_id)}
    products = db.query(Product).filter(Product.dealer_setup_id == workshop_id).all()
    discounts = (
        db.query(BrandDiscount)
        .filter(BrandDiscount.dealer_setup_id == workshop_id)
        .order_by(BrandDiscount.id)
        .all()
    )
    discounts_by_brand: dict[int, list[dict]] = {}
    for row in discounts:
        discounts_by_brand.setdefault(row.brand_id, []).append(
            {
                "kind": row.kind,
                "name": row.name,
                "mode": row.mode,
                "value": float(row.value),
                "unit": row.unit,
                "applies_to": row.applies_to,
                "get_count": row.get_count,
                "starts_on": row.starts_on,
                "ends_on": row.ends_on,
            }
        )
    today = workshop_today()
    here_rows = (
        db.query(StockLot.product_id, func.coalesce(func.sum(StockLot.quantity_unsold), 0))
        .filter(StockLot.location_id == location.id, StockLot.dealer_setup_id == workshop_id)
        .group_by(StockLot.product_id)
        .all()
    )
    here = {int(product_id): int(quantity) for product_id, quantity in here_rows}
    brand_rank = {brand.id: index for index, brand in enumerate(brands.values())}
    items = []
    for product in products:
        brand = brands.get(product.brand_id)
        size = sizes.get(product.size_id)
        size_label = size.label if size is not None else ""
        suggested = None
        if product.invoice_price is not None:
            landed = landing_cost(
                product_id=product.id,
                size=size_label,
                invoice=float(product.invoice_price),
                selling=float(product.selling_price) if product.selling_price is not None else 0.0,
                incentive=float(product.incentive),
                incentive_on_bill=product.incentive_on_bill,
                discounts=discounts_by_brand.get(product.brand_id, []),
                today=today,
            )
            suggested = _rupee(landed["bill"])
        items.append(
            {
                "product_id": product.id,
                "brand_code": brand.code if brand is not None else "",
                "brand_name": brand.name if brand is not None else "",
                "size": size_label,
                "pattern": product.pattern,
                "load_index": product.load_index,
                "speed_rating": product.speed_rating,
                "here_now": here.get(product.id, 0),
                "selling_price": float(product.selling_price) if product.selling_price is not None else None,
                "suggested_cost": suggested,
                "_brand_rank": brand_rank.get(product.brand_id, 999),
            }
        )
    items.sort(key=lambda row: (row["_brand_rank"], row["size"], row["pattern"], row["product_id"]))
    for row in items:
        del row["_brand_rank"]
    used = {row["brand_code"] for row in items if row["brand_code"]}
    brand_list = [
        {"code": brand.code, "name": brand.name}
        for brand in brands.values()
        if brand.code in used
    ]
    valuation = stock_valuation(db, workshop_id)
    location_value = next(
        (row for row in valuation["locations"] if row["location_id"] == location.id),
        {"quantity": 0, "value": 0.0},
    )
    return {
        "location_id": location.id,
        "location_name": location.name,
        "brands": brand_list,
        "products": items,
        "location_quantity": unsold_at_location(db, location.id),
        "location_value": location_value["value"],
        "stock_quantity": valuation["quantity"],
        "stock_value": valuation["value"],
        "message": message,
        "replayed": False,
    }


def _rupee(value: float) -> float:
    return float(Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _saved_message(name: str, quantity: int, value: Decimal | float) -> str:
    return f"{quantity} tyres added to {name} · ₹{money(value)} at cost."
