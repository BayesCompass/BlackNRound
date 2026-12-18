"""The only stock writer. Purchases and opening stock both land here."""

from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth.errors import AuthFailure
from app.models.inventory import PurchaseInvoice, PurchaseLine, StockLot, StockMovement
from app.models.products import Product
from app.services.product_cost import landing_cost

_DOT = re.compile(r"^(\d{1,2})/?(\d{2})$")
_DOT_MESSAGE = "DOT should be week/year, e.g. 38/26."


def money(value: Decimal | float | int) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def line_unit_cost(product_id: int, size: str, rate: Decimal, trade_percent: Decimal, on: date) -> Decimal:
    """HTML post cost: the line rate after its trade percent, via landing_cost."""
    landed = landing_cost(
        product_id=product_id,
        size=size,
        invoice=float(rate),
        selling=0,
        incentive=0,
        incentive_on_bill=False,
        discounts=[
            {
                "kind": "trade",
                "name": "Trade discount",
                "mode": "on",
                "value": float(trade_percent),
                "unit": "%",
                "applies_to": "All SKUs",
                "get_count": 1,
                "starts_on": None,
                "ends_on": None,
            }
        ],
        today=on,
    )
    return money(landed["bill"])


def parse_dot(value: str, *, on: date, size: str = "") -> str:
    """Empty is allowed. A value must be week/year and not a future week."""
    text = value.strip().replace(" ", "")
    if not text:
        return ""
    match = _DOT.fullmatch(text)
    week = int(match.group(1)) if match else 0
    if match is None or week < 1 or week > 53:
        raise AuthFailure(422, _dot_message(size))
    year = 2000 + int(match.group(2))
    manufactured = date(year, 1, 4) + timedelta(days=(week - 1) * 7)
    if manufactured > on:
        raise AuthFailure(422, _dot_message(size))
    return text


def _dot_message(size: str) -> str:
    if size:
        return f"DOT should be week/year, e.g. 38/26: check {size}."
    return _DOT_MESSAGE


def is_interstate(home_gstin: str, supplier_gstin: str) -> bool:
    """True when both GSTINs have a state code and the codes differ."""
    home = (home_gstin or "").strip()[:2]
    supplier = (supplier_gstin or "").strip()[:2]
    if not (home.isdigit() and len(home) == 2 and supplier.isdigit() and len(supplier) == 2):
        return False
    return home != supplier


def grouped_gst(parts: list[tuple[Decimal, Decimal]]) -> list[tuple[Decimal, Decimal, Decimal]]:
    """(rate, taxable, gst) rows, highest rate first. GST is round(taxable × rate) / 100."""
    by: dict[Decimal, Decimal] = {}
    for rate, taxable in parts:
        if taxable == 0:
            continue
        by[rate] = by.get(rate, Decimal("0")) + taxable
    rows: list[tuple[Decimal, Decimal, Decimal]] = []
    for rate in sorted(by, reverse=True):
        taxable = money(by[rate])
        gst = money(taxable * rate / Decimal("100"))
        rows.append((rate, taxable, gst))
    return rows


def receive_lot(
    db: Session,
    *,
    workshop_id: int,
    product_id: int,
    location_id: int,
    source: str,
    purchase_line_id: int | None,
    quantity: int,
    unit_cost: Decimal,
    dot: str,
    received_on: date,
    actor_id: int | None,
    note: str,
) -> StockLot:
    kind = "receipt" if source == "purchase" else "opening"
    lot = StockLot(
        dealer_setup_id=workshop_id,
        product_id=product_id,
        location_id=location_id,
        source=source,
        purchase_line_id=purchase_line_id,
        quantity_received=quantity,
        quantity_unsold=quantity,
        unit_cost=money(unit_cost),
        dot=dot,
        received_on=received_on,
    )
    db.add(lot)
    db.flush()
    db.add(
        StockMovement(
            dealer_setup_id=workshop_id,
            lot_id=lot.id,
            kind=kind,
            quantity=quantity,
            location_id=location_id,
            purchase_line_id=purchase_line_id,
            occurred_on=received_on,
            note=note,
            actor_user_id=actor_id,
        )
    )
    db.flush()
    return lot


def post_opening_stock(
    db: Session,
    *,
    workshop_id: int,
    product: Product,
    location_id: int,
    quantity: int,
    unit_cost: Decimal,
    dot: str,
    received_on: date,
    actor_id: int | None,
    size: str,
) -> StockLot:
    """Settings will call this. It writes the same lots as a purchase, with source opening."""
    if quantity < 1:
        raise AuthFailure(422, "Enter a quantity of at least 1.")
    if unit_cost < 0:
        raise AuthFailure(422, "The rate cannot be negative.")
    checked = parse_dot(dot, on=received_on, size=size)
    return receive_lot(
        db,
        workshop_id=workshop_id,
        product_id=product.id,
        location_id=location_id,
        source="opening",
        purchase_line_id=None,
        quantity=quantity,
        unit_cost=unit_cost,
        dot=checked,
        received_on=received_on,
        actor_id=actor_id,
        note="Opening stock",
    )


def sell_lots(
    db: Session,
    *,
    workshop_id: int,
    product_id: int,
    quantity: int,
    location_ids: list[int],
    occurred_on: date,
    actor_id: int,
    note: str,
) -> None:
    """Take unsold tyres oldest-first, main store before other visible locations."""
    from app.models.access import Location

    if quantity < 1:
        raise AuthFailure(422, "Enter a quantity of at least 1.")
    if not location_ids:
        raise AuthFailure(422, "Not enough stock for this bill.")
    ordered_ids = [
        row[0]
        for row in (
            db.query(StockLot.id)
            .join(Location, Location.id == StockLot.location_id)
            .filter(
                StockLot.dealer_setup_id == workshop_id,
                StockLot.product_id == product_id,
                StockLot.location_id.in_(location_ids),
                StockLot.quantity_unsold > 0,
            )
            .order_by(Location.is_main.desc(), StockLot.received_on, StockLot.id)
            .all()
        )
    ]
    locked = {
        lot.id: lot
        for lot in db.query(StockLot).filter(StockLot.id.in_(ordered_ids)).with_for_update().all()
    } if ordered_ids else {}
    lots = [locked[lot_id] for lot_id in ordered_ids if lot_id in locked]
    available = sum(lot.quantity_unsold for lot in lots)
    if available < quantity:
        raise AuthFailure(422, "Not enough stock for this bill.")
    need = quantity
    for lot in lots:
        if need == 0:
            break
        take = min(need, lot.quantity_unsold)
        lot.quantity_unsold -= take
        need -= take
        db.add(
            StockMovement(
                dealer_setup_id=workshop_id,
                lot_id=lot.id,
                kind="sale",
                quantity=take,
                location_id=lot.location_id,
                occurred_on=occurred_on,
                note=note,
                actor_user_id=actor_id,
            )
        )
    db.flush()


def unsold_by_product(db: Session, workshop_id: int) -> dict[int, int]:
    rows = (
        db.query(StockLot.product_id, func.coalesce(func.sum(StockLot.quantity_unsold), 0))
        .filter(StockLot.dealer_setup_id == workshop_id)
        .group_by(StockLot.product_id)
        .all()
    )
    return {int(product_id): int(quantity) for product_id, quantity in rows}


def unsold_at_location(db: Session, location_id: int) -> int:
    total = (
        db.query(func.coalesce(func.sum(StockLot.quantity_unsold), 0))
        .filter(StockLot.location_id == location_id)
        .scalar()
    )
    return int(total or 0)


def stock_valuation(db: Session, workshop_id: int) -> dict[str, object]:
    """Unsold quantity times the cost stored on the lot. Analytics will read this."""
    rows = (
        db.query(
            StockLot.location_id,
            func.coalesce(func.sum(StockLot.quantity_unsold), 0),
            func.coalesce(func.sum(StockLot.quantity_unsold * StockLot.unit_cost), 0),
        )
        .filter(StockLot.dealer_setup_id == workshop_id)
        .group_by(StockLot.location_id)
        .all()
    )
    locations = [
        {"location_id": int(location_id), "quantity": int(quantity), "value": float(money(value))}
        for location_id, quantity, value in rows
    ]
    return {
        "quantity": sum(item["quantity"] for item in locations),
        "value": float(money(sum(Decimal(str(item["value"])) for item in locations))) if locations else 0.0,
        "locations": locations,
    }


def purchase_measure(
    db: Session,
    workshop_id: int,
    brand_id: int,
    target_type: str,
    starts_on: date,
    ends_on: date,
) -> float:
    """Posted inward only. Tyres are quantity. Value is taxable after the line trade percent."""
    column = PurchaseLine.quantity if target_type == "Tyres" else PurchaseLine.taxable_amount
    total = (
        db.query(func.coalesce(func.sum(column), 0))
        .join(PurchaseInvoice, PurchaseInvoice.id == PurchaseLine.invoice_id)
        .join(Product, Product.id == PurchaseLine.product_id)
        .filter(
            PurchaseInvoice.dealer_setup_id == workshop_id,
            Product.brand_id == brand_id,
            PurchaseInvoice.invoice_date >= starts_on,
            PurchaseInvoice.invoice_date <= ends_on,
        )
        .scalar()
    )
    return float(total or 0)
