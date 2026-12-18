"""Analytics over saved bills, stock, purchases, complaints, and schemes.

Figures come from those records. Sales stay before GST. Collections are payments.
Stock value is unsold lots. Purchases are posted inward. Opening stock is stock, not a purchase.
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth.errors import AuthFailure
from app.auth.locations import visible_location_ids
from app.auth.permissions import capabilities_for
from app.models.access import Location, User
from app.models.analytics import CALL_OUTCOMES, AnalyticsCallLog
from app.models.billing import Complaint, Customer, LostSale, SalesBill, SalesBillLine, SalesBillService, CustomerPayment
from app.models.inventory import PurchaseInvoice, PurchaseLine, StockLot, StockMovement
from app.models.orders import PurchaseOrder, SalesOrder
from app.models.products import BrandDiscount, CatalogueBrand, Product, Scheme, TyreSize
from app.services.inventory import money, purchase_measure
from app.services.product_cost import landing_cost, rim_of
from app.services.products_admin import _scheme_item
from app.utils.dates import WORKSHOP_ZONE, workshop_today

TABS = ("profit", "sales", "customers", "stock", "service")
PERIODS = {
    "mtd": "This month",
    "lm": "Last month",
    "qtr": "This quarter",
    "fy": "This FY",
    "l12": "Last 12 months",
    "custom": "Custom",
}
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
FULL_TABS = ("owner", "manager")
SPEND_BANDS = (
    ("Under ₹2,000", 0, 2000),
    ("₹2,000–10,000", 2000, 10000),
    ("₹10,000–25,000", 10000, 25000),
    ("₹25,000–50,000", 25000, 50000),
    ("₹50,000 and more", 50000, 10**12),
)


def _num(value: Decimal | float | int | None) -> float:
    return float(money(value or 0))


def _month_start(day: date) -> date:
    return day.replace(day=1)


def _add_months(day: date, months: int) -> date:
    month = day.month - 1 + months
    year = day.year + month // 12
    month = month % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _fy_start(day: date) -> date:
    year = day.year if day.month >= 4 else day.year - 1
    return date(year, 4, 1)


def _quarter_start(day: date) -> date:
    if day.month >= 4:
        month = 4 + ((day.month - 4) // 3) * 3
        return date(day.year, month, 1)
    return date(day.year, 1, 1)


def resolve_period(period: str, start: date | None, end: date | None, today: date) -> dict:
    if period not in PERIODS:
        raise AuthFailure(422, "Choose a period.")
    if period == "mtd":
        first, last = _month_start(today), today
    elif period == "lm":
        last = _month_start(today) - timedelta(days=1)
        first = _month_start(last)
    elif period == "qtr":
        first, last = _quarter_start(today), today
    elif period == "fy":
        first, last = _fy_start(today), today
    elif period == "l12":
        first, last = _add_months(_month_start(today), -11), today
    else:
        if start is None or end is None:
            raise AuthFailure(422, "Enter a start date and an end date.")
        if start > end:
            raise AuthFailure(422, "The start date must be on or before the end date.")
        first, last = start, end
    return {
        "key": period,
        "label": PERIODS[period],
        "start": first.isoformat(),
        "end": last.isoformat(),
        "days": (last - first).days + 1,
    }


def _scope(actor: User) -> str:
    return str(capabilities_for(actor.role).get("analytics_scope") or "none")


def _see_cost(actor: User) -> bool:
    return bool(capabilities_for(actor.role).get("see_cost"))


def _default_tab(actor: User) -> str:
    return "profit" if actor.role in FULL_TABS else "stock"


def _discount_rows(rows: list[BrandDiscount]) -> list[dict]:
    return [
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
        for row in rows
    ]


class _Books:
    def __init__(self, db: Session, actor: User, today: date) -> None:
        self.db = db
        self.actor = actor
        self.today = today
        self.workshop = actor.dealer_setup_id
        self.location_ids = visible_location_ids(db, actor) or [-1]
        self.brands = {
            row.id: row
            for row in db.query(CatalogueBrand).filter(CatalogueBrand.dealer_setup_id == self.workshop).all()
        }
        self.brand_by_code = {row.code: row for row in self.brands.values()}
        self.sizes = {
            row.id: row.label
            for row in db.query(TyreSize).filter(TyreSize.dealer_setup_id == self.workshop).all()
        }
        self.products = {
            row.id: row for row in db.query(Product).filter(Product.dealer_setup_id == self.workshop).all()
        }
        discounts = db.query(BrandDiscount).filter(BrandDiscount.dealer_setup_id == self.workshop).all()
        self.discounts: dict[int, list[BrandDiscount]] = {}
        for row in discounts:
            self.discounts.setdefault(row.brand_id, []).append(row)
        self.cost_cache: dict[int, dict] = {}

    def product_cost(self, product_id: int) -> dict:
        cached = self.cost_cache.get(product_id)
        if cached is not None:
            return cached
        product = self.products.get(product_id)
        if product is None:
            empty = {"after": 0.0, "true_nlc": 0.0, "bill": 0.0}
            self.cost_cache[product_id] = empty
            return empty
        size = self.sizes.get(product.size_id, "")
        result = landing_cost(
            product_id=product.id,
            size=size,
            invoice=float(product.invoice_price) if product.invoice_price is not None else 0.0,
            selling=float(product.selling_price) if product.selling_price is not None else 0.0,
            incentive=float(product.incentive),
            incentive_on_bill=product.incentive_on_bill,
            discounts=_discount_rows(self.discounts.get(product.brand_id, [])),
            today=self.today,
        )
        self.cost_cache[product_id] = result
        return result

    def size_price(self, size: str) -> float:
        prices = [
            float(product.selling_price)
            for product in self.products.values()
            if self.sizes.get(product.size_id) == size and product.selling_price
        ]
        return min(prices) if prices else 0.0


def _in_range(day: date, start: date, end: date) -> bool:
    return start <= day <= end


def _units(books: _Books, start: date, end: date, brand: str, size: str, weekday: str) -> list[dict]:
    bills = (
        books.db.query(SalesBill)
        .filter(
            SalesBill.dealer_setup_id == books.workshop,
            SalesBill.bill_date >= start,
            SalesBill.bill_date <= end,
        )
        .all()
    )
    if not bills:
        return []
    bill_ids = [row.id for row in bills]
    bill_by_id = {row.id: row for row in bills}
    lines = books.db.query(SalesBillLine).filter(SalesBillLine.bill_id.in_(bill_ids)).all()
    numbers = [row.number for row in bills]
    movements = (
        books.db.query(StockMovement, StockLot)
        .join(StockLot, StockLot.id == StockMovement.lot_id)
        .filter(
            StockMovement.dealer_setup_id == books.workshop,
            StockMovement.kind == "sale",
            StockMovement.note.in_(numbers or [""]),
        )
        .all()
    )
    cogs: dict[tuple[str, int], Decimal] = {}
    for movement, lot in movements:
        key = (movement.note, lot.product_id)
        cogs[key] = cogs.get(key, Decimal("0")) + money(lot.unit_cost) * movement.quantity
    line_totals: dict[int, Decimal] = {}
    for line in lines:
        line_totals[line.bill_id] = line_totals.get(line.bill_id, Decimal("0")) + money(line.amount)
    units: list[dict] = []
    for line in lines:
        bill = bill_by_id[line.bill_id]
        if brand != "all" and line.brand_code != brand:
            continue
        if size != "all" and line.size != size:
            continue
        if weekday != "all" and WEEKDAYS[bill.bill_date.weekday()] != weekday:
            continue
        gross = line_totals.get(bill.id) or Decimal("0")
        share = (money(line.amount) / gross) if gross else Decimal("0")
        net = money(money(bill.tyre_amount) * share)
        cost = books.product_cost(line.product_id)
        units.append(
            {
                "bill_id": bill.id,
                "bill_number": bill.number,
                "day": bill.bill_date,
                "customer_id": bill.customer_id,
                "segment": bill.segment,
                "product_id": line.product_id,
                "brand_code": line.brand_code,
                "brand_name": line.brand_name,
                "size": line.size,
                "pattern": line.pattern,
                "quantity": line.quantity,
                "sales": net,
                "cogs": money(cogs.get((bill.number, line.product_id), Decimal("0"))),
                "after": money(Decimal(str(cost["after"])) * line.quantity),
                "true_nlc": money(Decimal(str(cost["true_nlc"])) * line.quantity),
            }
        )
    return units


def _scheme_accrual(books: _Books, start: date, end: date, brand: str) -> tuple[list[dict], dict[str, float]]:
    rows = books.db.query(Scheme).filter(Scheme.dealer_setup_id == books.workshop).all()
    items = []
    by_brand: dict[str, float] = {}
    for row in rows:
        brand_row = books.brands.get(row.brand_id)
        if brand_row is None:
            continue
        if brand != "all" and brand_row.code != brand:
            continue
        achieved = purchase_measure(books.db, books.workshop, row.brand_id, row.target_type, row.starts_on, row.ends_on)
        item = _scheme_item(row, brand_row, books.today, achieved)
        if item["hit"]:
            amount = float(item["earned"])
        elif float(item["on_pace"]) >= 1:
            projected = (achieved / max(1, (min(books.today, row.ends_on) - row.starts_on).days + 1)) * (
                (row.ends_on - row.starts_on).days + 1
            )
            if row.benefit_type == "₹/tyre":
                amount = float(row.benefit_value) * achieved
            elif row.benefit_type == "%":
                amount = (float(row.benefit_value) / 100) * achieved
            else:
                amount = 0.0
            del projected
        else:
            amount = 0.0
        overlap_start = max(start, row.starts_on)
        overlap_end = min(end, row.ends_on, books.today)
        overlap = max(0, (overlap_end - overlap_start).days + 1)
        span = max(1, (min(row.ends_on, books.today) - row.starts_on).days + 1)
        accrued = amount * (overlap / span)
        items.append(
            {
                "id": row.id,
                "brand_code": brand_row.code,
                "brand_name": brand_row.name,
                "name": row.name,
                "achieved": achieved,
                "target": float(row.target),
                "accrued": _num(accrued),
                "hit": item["hit"],
            }
        )
        by_brand[brand_row.code] = by_brand.get(brand_row.code, 0.0) + accrued
    return items, by_brand


def _free_by_brand(books: _Books, start: date, end: date, brand: str) -> dict[str, float]:
    bills = (
        books.db.query(SalesBill)
        .filter(
            SalesBill.dealer_setup_id == books.workshop,
            SalesBill.bill_date >= start,
            SalesBill.bill_date <= end,
        )
        .all()
    )
    if not bills:
        return {}
    services = (
        books.db.query(SalesBillService)
        .filter(SalesBillService.bill_id.in_([row.id for row in bills]), SalesBillService.free.is_(True))
        .all()
    )
    lines = books.db.query(SalesBillLine).filter(SalesBillLine.bill_id.in_([row.id for row in bills])).all()
    brand_of: dict[int, str] = {}
    for line in lines:
        brand_of.setdefault(line.bill_id, line.brand_code)
    totals: dict[str, float] = {}
    for service in services:
        code = brand_of.get(service.bill_id, "")
        if brand != "all" and code != brand:
            continue
        value = float(money(service.rate) * service.quantity)
        totals[code] = totals.get(code, 0.0) + value
    return totals


def _profit(books: _Books, period: dict, brand: str, see_cost: bool) -> dict:
    start = date.fromisoformat(period["start"])
    end = date.fromisoformat(period["end"])
    units = _units(books, start, end, brand, "all", "all")
    schemes, scheme_by_brand = _scheme_accrual(books, start, end, brand)
    free = _free_by_brand(books, start, end, brand)
    complaints = (
        books.db.query(Complaint)
        .filter(
            Complaint.dealer_setup_id == books.workshop,
            Complaint.complained_on >= start,
            Complaint.complained_on <= end,
        )
        .all()
    )
    complaint_by_brand: dict[str, int] = {}
    for row in complaints:
        complaint_by_brand[row.brand_code] = complaint_by_brand.get(row.brand_code, 0) + 1
    stock_value = _stock_value_by_brand(books, brand)
    days = max(1, period["days"])
    annual = 365 / days
    brands: dict[str, dict] = {}
    for unit in units:
        row = brands.setdefault(
            unit["brand_code"],
            {
                "brand_code": unit["brand_code"],
                "brand_name": unit["brand_name"],
                "units": 0,
                "sales": Decimal("0"),
                "cogs": Decimal("0"),
                "after": Decimal("0"),
                "free": 0.0,
                "scheme": 0.0,
            },
        )
        row["units"] += unit["quantity"]
        row["sales"] += unit["sales"]
        row["cogs"] += unit["cogs"]
        row["after"] += unit["after"]
    for code, value in scheme_by_brand.items():
        brands.setdefault(
            code,
            {
                "brand_code": code,
                "brand_name": books.brand_by_code[code].name if code in books.brand_by_code else code,
                "units": 0,
                "sales": Decimal("0"),
                "cogs": Decimal("0"),
                "after": Decimal("0"),
                "free": 0.0,
                "scheme": 0.0,
            },
        )["scheme"] = value
    for code, value in free.items():
        if not code:
            continue
        brands.setdefault(
            code,
            {
                "brand_code": code,
                "brand_name": books.brand_by_code[code].name if code in books.brand_by_code else code,
                "units": 0,
                "sales": Decimal("0"),
                "cogs": Decimal("0"),
                "after": Decimal("0"),
                "free": 0.0,
                "scheme": 0.0,
            },
        )["free"] = value
    prior_start = _shift_year(start)
    prior_end = _shift_year(end)
    prior_units = _units(books, prior_start, prior_end, brand, "all", "all")
    prior_sales: dict[str, Decimal] = {}
    prior_margin: dict[str, Decimal] = {}
    for unit in prior_units:
        prior_sales[unit["brand_code"]] = prior_sales.get(unit["brand_code"], Decimal("0")) + unit["sales"]
        prior_margin[unit["brand_code"]] = prior_margin.get(unit["brand_code"], Decimal("0")) + (
            unit["sales"] - unit["true_nlc"]
        )
    brand_rows = []
    for row in brands.values():
        sales = row["sales"]
        bill_margin = sales - row["cogs"]
        true_margin = bill_margin + row["after"] + money(row["scheme"]) - money(row["free"])
        stock = stock_value.get(row["brand_code"], 0.0)
        turns = (float(row["cogs"]) * annual / stock) if stock else 0.0
        margin_pct = float(true_margin / sales) if sales else 0.0
        prior = prior_sales.get(row["brand_code"], Decimal("0"))
        prior_pct = float(prior_margin.get(row["brand_code"], Decimal("0")) / prior) if prior else None
        item = {
            "brand_code": row["brand_code"],
            "brand_name": row["brand_name"],
            "units": row["units"],
            "sales": _num(sales),
            "bill_margin": _num(bill_margin),
            "after": _num(row["after"]),
            "schemes": _num(row["scheme"]),
            "free_service": _num(row["free"]),
            "true_margin": _num(true_margin),
            "margin_pct": margin_pct,
            "stock_value": stock,
            "turns": turns,
            "return_on_stock": margin_pct * turns,
            "complaints": complaint_by_brand.get(row["brand_code"], 0),
            "vs_ly_pts": None if prior_pct is None else (margin_pct - prior_pct) * 100,
        }
        if not see_cost:
            for key in ("bill_margin", "after", "schemes", "free_service", "true_margin", "margin_pct", "stock_value", "turns", "return_on_stock", "vs_ly_pts"):
                item.pop(key, None)
        brand_rows.append(item)
    brand_rows.sort(key=lambda row: row.get("true_margin", row["sales"]), reverse=True)
    sizes: dict[str, dict] = {}
    for unit in units:
        row = sizes.setdefault(unit["size"], {"size": unit["size"], "units": 0, "sales": Decimal("0"), "margin": Decimal("0")})
        row["units"] += unit["quantity"]
        row["sales"] += unit["sales"]
        row["margin"] += unit["sales"] - unit["true_nlc"]
    size_rows = []
    margin_total = sum((row["margin"] for row in sizes.values()), Decimal("0"))
    for row in sorted(sizes.values(), key=lambda item: item["margin"], reverse=True):
        sales = row["sales"]
        item = {
            "size": row["size"],
            "units": row["units"],
            "sales": _num(sales),
            "margin": _num(row["margin"]),
            "margin_pct": float(row["margin"] / sales) if sales else 0.0,
            "per_tyre": _num(row["margin"] / row["units"]) if row["units"] else 0.0,
            "share": float(row["margin"] / margin_total) if margin_total else 0.0,
        }
        if not see_cost:
            item.pop("margin")
            item.pop("margin_pct")
            item.pop("per_tyre")
            item.pop("share")
        size_rows.append(item)
    months = _month_profit(books, brand, see_cost)
    points = _margin_turns(books, units, brand, annual, see_cost)
    sales_total = sum((unit["sales"] for unit in units), Decimal("0"))
    true_total = sum(Decimal(str(row.get("true_margin", 0))) for row in brand_rows)
    lead = _lead(brand_rows, see_cost)
    return {
        "lead": lead,
        "months": months,
        "brands": brand_rows,
        "sizes": size_rows,
        "schemes": schemes,
        "points": points,
        "totals": {
            "units": sum(unit["quantity"] for unit in units),
            "sales": _num(sales_total),
            "true_margin": _num(true_total) if see_cost else None,
        },
    }


def _shift_year(day: date) -> date:
    try:
        return day.replace(year=day.year - 1)
    except ValueError:
        return day.replace(year=day.year - 1, day=28)


def _lead(rows: list[dict], see_cost: bool) -> str:
    if not rows or not see_cost:
        return "No tyre sales in this period." if not rows else "Sales are shown without margin."
    ranked = [row for row in rows if row["sales"]]
    if not ranked:
        return "No tyre sales in this period."
    best = max(ranked, key=lambda row: row["margin_pct"])
    worst = min(ranked, key=lambda row: row["margin_pct"])
    extra = sum(row["after"] + row["schemes"] for row in rows)
    return (
        f"{best['brand_name']} earns the most per rupee sold ({best['margin_pct'] * 100:.1f}% true margin). "
        f"{worst['brand_name']} earns the least ({worst['margin_pct'] * 100:.1f}%). "
        f"After-bill money and schemes add ₹{extra:,.0f} on top of the bill margin."
    )


def _month_profit(books: _Books, brand: str, see_cost: bool) -> list[dict]:
    today = books.today
    rows = []
    cursor = _add_months(_month_start(today), -11)
    while cursor <= _month_start(today):
        last = min(today, date(cursor.year, cursor.month, calendar.monthrange(cursor.year, cursor.month)[1]))
        units = _units(books, cursor, last, brand, "all", "all")
        schemes, _by = _scheme_accrual(books, cursor, last, brand)
        free = sum(_free_by_brand(books, cursor, last, brand).values())
        sales = sum((unit["sales"] for unit in units), Decimal("0"))
        cogs = sum((unit["cogs"] for unit in units), Decimal("0"))
        after = sum((unit["after"] for unit in units), Decimal("0"))
        scheme = sum(Decimal(str(item["accrued"])) for item in schemes)
        bill_margin = sales - cogs
        true_margin = bill_margin + after + scheme - money(free)
        item = {
            "month": cursor.strftime("%b %y"),
            "partial": cursor.month == today.month and cursor.year == today.year,
            "units": sum(unit["quantity"] for unit in units),
            "sales": _num(sales),
            "bill_margin": _num(bill_margin),
            "after": _num(after),
            "schemes": _num(scheme),
            "free_service": _num(free),
            "true_margin": _num(true_margin),
            "margin_pct": float(true_margin / sales) if sales else 0.0,
        }
        if not see_cost:
            for key in ("bill_margin", "after", "schemes", "free_service", "true_margin", "margin_pct"):
                item.pop(key)
        rows.append(item)
        cursor = _add_months(cursor, 1)
    return rows


def _stock_value_by_brand(books: _Books, brand: str) -> dict[str, float]:
    lots = (
        books.db.query(StockLot, Product)
        .join(Product, Product.id == StockLot.product_id)
        .filter(
            StockLot.dealer_setup_id == books.workshop,
            StockLot.location_id.in_(books.location_ids),
            StockLot.quantity_unsold > 0,
        )
        .all()
    )
    totals: dict[str, float] = {}
    for lot, product in lots:
        code = books.brands[product.brand_id].code
        if brand != "all" and code != brand:
            continue
        totals[code] = totals.get(code, 0.0) + float(money(lot.unit_cost) * lot.quantity_unsold)
    return totals


def _margin_turns(books: _Books, units: list[dict], brand: str, annual: float, see_cost: bool) -> dict:
    if not see_cost:
        return {"brand": [], "size": [], "sku": []}
    stock = _stock_snapshot(books, brand)
    brand_points = []
    by_brand: dict[str, dict] = {}
    for unit in units:
        row = by_brand.setdefault(unit["brand_code"], {"sales": Decimal("0"), "margin": Decimal("0"), "cogs": Decimal("0"), "name": unit["brand_name"]})
        row["sales"] += unit["sales"]
        row["cogs"] += unit["cogs"]
        row["margin"] += unit["sales"] - unit["cogs"] + unit["after"]
    for code, row in by_brand.items():
        held = stock["brand"].get(code, 0.0)
        sales = row["sales"]
        brand_points.append(
            {
                "label": row["name"],
                "brand_code": code,
                "margin": float(row["margin"] / sales) if sales else 0.0,
                "turns": (float(row["cogs"]) * annual / held) if held else 0.0,
                "sales": _num(sales),
            }
        )
    size_points = []
    by_size: dict[str, dict] = {}
    for unit in units:
        row = by_size.setdefault(unit["size"], {"sales": Decimal("0"), "margin": Decimal("0"), "cogs": Decimal("0")})
        row["sales"] += unit["sales"]
        row["cogs"] += unit["cogs"]
        row["margin"] += unit["sales"] - unit["true_nlc"]
    for size, row in by_size.items():
        held = stock["size"].get(size, 0.0)
        if held <= 0:
            continue
        sales = row["sales"]
        size_points.append(
            {
                "label": size,
                "brand_code": None,
                "margin": float(row["margin"] / sales) if sales else 0.0,
                "turns": float(row["cogs"]) * annual / held,
                "sales": _num(sales),
            }
        )
    sku_points = []
    by_sku: dict[int, dict] = {}
    for unit in units:
        row = by_sku.setdefault(unit["product_id"], {"sales": Decimal("0"), "cogs": Decimal("0"), "label": f"{unit['brand_name']} {unit['size']}", "brand": unit["brand_code"], "product": unit["product_id"]})
        row["sales"] += unit["sales"]
        row["cogs"] += unit["cogs"]
    for product_id, row in by_sku.items():
        held = stock["sku"].get(product_id, 0.0)
        if held <= 0:
            continue
        cost = books.product_cost(product_id)
        product = books.products.get(product_id)
        selling = float(product.selling_price) if product is not None and product.selling_price is not None else 0.0
        margin = ((selling - float(cost["true_nlc"])) / selling) if selling else 0.0
        sku_points.append(
            {
                "label": row["label"],
                "brand_code": row["brand"],
                "margin": margin,
                "turns": float(row["cogs"]) * annual / held,
                "sales": _num(row["sales"]),
            }
        )
    return {"brand": brand_points, "size": size_points, "sku": sku_points}


def _stock_snapshot(books: _Books, brand: str) -> dict:
    lots = (
        books.db.query(StockLot, Product)
        .join(Product, Product.id == StockLot.product_id)
        .filter(
            StockLot.dealer_setup_id == books.workshop,
            StockLot.location_id.in_(books.location_ids),
            StockLot.quantity_unsold > 0,
        )
        .all()
    )
    brand_value: dict[str, float] = {}
    size_value: dict[str, float] = {}
    sku_value: dict[int, float] = {}
    for lot, product in lots:
        code = books.brands[product.brand_id].code
        if brand != "all" and code != brand:
            continue
        value = float(money(lot.unit_cost) * lot.quantity_unsold)
        size = books.sizes.get(product.size_id, "")
        brand_value[code] = brand_value.get(code, 0.0) + value
        size_value[size] = size_value.get(size, 0.0) + value
        sku_value[product.id] = sku_value.get(product.id, 0.0) + value
    return {"brand": brand_value, "size": size_value, "sku": sku_value}


def _sales(books: _Books, period: dict, brand: str, size: str, weekday: str, see_cost: bool) -> dict:
    start = date.fromisoformat(period["start"])
    end = date.fromisoformat(period["end"])
    units = _units(books, start, end, brand, size, weekday)
    tyres = sum(unit["quantity"] for unit in units)
    sales = sum((unit["sales"] for unit in units), Decimal("0"))
    margin = sum((unit["sales"] - unit["true_nlc"] for unit in units), Decimal("0"))
    bills = {unit["bill_id"] for unit in units}
    bill_rows = (
        books.db.query(SalesBill)
        .filter(SalesBill.id.in_(bills or [-1]))
        .all()
        if bills
        else []
    )
    gst = sum((money(row.gst_amount) for row in bill_rows), Decimal("0"))
    payments = (
        books.db.query(func.coalesce(func.sum(CustomerPayment.amount), 0))
        .join(SalesBill, SalesBill.id == CustomerPayment.bill_id)
        .filter(
            SalesBill.dealer_setup_id == books.workshop,
            CustomerPayment.paid_on >= start,
            CustomerPayment.paid_on <= end,
        )
        .scalar()
    )
    lost_rows = (
        books.db.query(LostSale)
        .filter(
            LostSale.dealer_setup_id == books.workshop,
            LostSale.lost_on >= start,
            LostSale.lost_on <= end,
        )
        .all()
    )
    lost: dict[str, dict] = {}
    for row in lost_rows:
        if size != "all" and row.size != size:
            continue
        item = lost.setdefault(row.reason, {"reason": row.reason, "count": 0, "quantity": 0, "value": 0.0})
        item["count"] += 1
        item["quantity"] += row.quantity
        item["value"] += row.quantity * books.size_price(row.size)
    stock_qty = _stock_qty(books, brand, size)
    by_size: dict[str, dict] = {}
    by_brand: dict[str, dict] = {}
    weekday_counts = {name: 0 for name in WEEKDAYS}
    for unit in units:
        weekday_counts[WEEKDAYS[unit["day"].weekday()]] += unit["quantity"]
        size_row = by_size.setdefault(unit["size"], {"size": unit["size"], "tyres": 0, "sales": Decimal("0"), "margin": Decimal("0")})
        size_row["tyres"] += unit["quantity"]
        size_row["sales"] += unit["sales"]
        size_row["margin"] += unit["sales"] - unit["true_nlc"]
        brand_row = by_brand.setdefault(
            unit["brand_code"],
            {"brand_code": unit["brand_code"], "brand_name": unit["brand_name"], "tyres": 0, "sales": Decimal("0"), "margin": Decimal("0")},
        )
        brand_row["tyres"] += unit["quantity"]
        brand_row["sales"] += unit["sales"]
        brand_row["margin"] += unit["sales"] - unit["true_nlc"]
    trend_start = _add_months(_month_start(books.today), -11)
    trend_units = _units(books, trend_start, books.today, brand, size, weekday)
    months = []
    cursor = trend_start
    while cursor <= _month_start(books.today):
        chosen = [unit for unit in trend_units if unit["day"].year == cursor.year and unit["day"].month == cursor.month]
        month_sales = sum((unit["sales"] for unit in chosen), Decimal("0"))
        month_margin = sum((unit["sales"] - unit["true_nlc"] for unit in chosen), Decimal("0"))
        qty = sum(unit["quantity"] for unit in chosen)
        months.append(
            {
                "label": cursor.strftime("%b %y"),
                "tyres": qty,
                "sales": _num(month_sales),
                "margin_pct": float(month_margin / month_sales) if month_sales and see_cost else None,
                "avg_price": _num(month_sales / qty) if qty else None,
                "partial": cursor.month == books.today.month and cursor.year == books.today.year,
            }
        )
        cursor = _add_months(cursor, 1)
    quarters: dict[str, dict] = {}
    for month in months:
        stamp = date(2000 + int(month["label"].split()[1]), ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"].index(month["label"].split()[0]) + 1, 1)
        fy = stamp.year if stamp.month >= 4 else stamp.year - 1
        q = ((stamp.month - 4) % 12) // 3 + 1
        key = f"Q{q} FY{fy}-{str(fy + 1)[-2:]}"
        row = quarters.setdefault(key, {"label": key, "tyres": 0, "sales": 0.0, "margin": 0.0, "sales_for_margin": 0.0})
        row["tyres"] += month["tyres"]
        row["sales"] += month["sales"]
        if month["margin_pct"] is not None:
            row["margin"] += month["margin_pct"] * month["sales"]
            row["sales_for_margin"] += month["sales"]
    quarter_rows = []
    for row in quarters.values():
        quarter_rows.append(
            {
                "label": row["label"],
                "tyres": row["tyres"],
                "sales": row["sales"],
                "margin_pct": (row["margin"] / row["sales_for_margin"]) if row["sales_for_margin"] else None,
                "avg_price": (row["sales"] / row["tyres"]) if row["tyres"] else None,
            }
        )
    payload = {
        "tyres": tyres,
        "tyre_sales": _num(sales),
        "bills": len(bills),
        "gst": _num(gst),
        "collected": _num(payments),
        "average_price": _num(sales / tyres) if tyres else 0.0,
        "true_margin": _num(margin) if see_cost else None,
        "margin_pct": float(margin / sales) if sales and see_cost else None,
        "weekdays": [{"day": name, "tyres": weekday_counts[name]} for name in WEEKDAYS],
        "lost": sorted(lost.values(), key=lambda row: row["value"], reverse=True),
        "by_size": [
            {
                "size": row["size"],
                "tyres": row["tyres"],
                "sales": _num(row["sales"]),
                "share": float(row["sales"] / sales) if sales else 0.0,
                "margin_pct": float(row["margin"] / row["sales"]) if row["sales"] and see_cost else None,
                "stock": stock_qty["size"].get(row["size"], 0),
            }
            for row in sorted(by_size.values(), key=lambda item: item["sales"], reverse=True)
        ],
        "by_brand": [
            {
                "brand_code": row["brand_code"],
                "brand_name": row["brand_name"],
                "tyres": row["tyres"],
                "sales": _num(row["sales"]),
                "share": float(row["sales"] / sales) if sales else 0.0,
                "margin_pct": float(row["margin"] / row["sales"]) if row["sales"] and see_cost else None,
                "stock": stock_qty["brand"].get(row["brand_code"], 0),
            }
            for row in sorted(by_brand.values(), key=lambda item: item["sales"], reverse=True)
        ],
        "months": months,
        "quarters": quarter_rows,
    }
    if not see_cost:
        payload.pop("true_margin")
        payload.pop("margin_pct")
    return payload


def _stock_qty(books: _Books, brand: str, size: str) -> dict:
    lots = (
        books.db.query(StockLot, Product)
        .join(Product, Product.id == StockLot.product_id)
        .filter(
            StockLot.dealer_setup_id == books.workshop,
            StockLot.location_id.in_(books.location_ids),
            StockLot.quantity_unsold > 0,
        )
        .all()
    )
    by_brand: dict[str, int] = {}
    by_size: dict[str, int] = {}
    for lot, product in lots:
        code = books.brands[product.brand_id].code
        label = books.sizes.get(product.size_id, "")
        if brand != "all" and code != brand:
            continue
        if size != "all" and label != size:
            continue
        by_brand[code] = by_brand.get(code, 0) + lot.quantity_unsold
        by_size[label] = by_size.get(label, 0) + lot.quantity_unsold
    return {"brand": by_brand, "size": by_size}


def _customers(books: _Books, period: dict) -> dict:
    start = date.fromisoformat(period["start"])
    end = date.fromisoformat(period["end"])
    bills = (
        books.db.query(SalesBill)
        .filter(
            SalesBill.dealer_setup_id == books.workshop,
            SalesBill.bill_date >= start,
            SalesBill.bill_date <= end,
        )
        .all()
    )
    first_rows = (
        books.db.query(SalesBill.customer_id, func.min(SalesBill.bill_date))
        .filter(SalesBill.dealer_setup_id == books.workshop)
        .group_by(SalesBill.customer_id)
        .all()
    )
    first = {customer_id: day for customer_id, day in first_rows}
    grouped: dict[int, dict] = {}
    for bill in bills:
        row = grouped.setdefault(
            bill.customer_id,
            {"spend": Decimal("0"), "bills": 0, "tyres": 0, "tyre_bills": 0, "service_bills": 0, "segment": bill.segment, "name": bill.customer_name},
        )
        row["spend"] += money(bill.tyre_amount) + money(bill.service_amount)
        row["bills"] += 1
        row["tyres"] += bill.tyre_count
        if bill.service_only or bill.tyre_count == 0:
            row["service_bills"] += 1
        else:
            row["tyre_bills"] += 1
    customers = len(grouped)
    new = sum(1 for customer_id in grouped if _in_range(first.get(customer_id, start), start, end))
    returning = customers - new
    spend = sum((row["spend"] for row in grouped.values()), Decimal("0"))
    returning_spend = sum(
        (row["spend"] for customer_id, row in grouped.items() if not _in_range(first.get(customer_id, start), start, end)),
        Decimal("0"),
    )
    segments: dict[str, dict] = {}
    for customer_id, row in grouped.items():
        item = segments.setdefault(row["segment"], {"segment": row["segment"], "customers": 0, "sales": Decimal("0"), "returned": 0})
        item["customers"] += 1
        item["sales"] += row["spend"]
        if not _in_range(first.get(customer_id, start), start, end):
            item["returned"] += 1
    mix = {"Tyres only": [], "Service only": [], "Tyres + service": []}
    for row in grouped.values():
        if row["tyre_bills"] and row["service_bills"]:
            mix["Tyres + service"].append(row)
        elif row["tyre_bills"]:
            mix["Tyres only"].append(row)
        else:
            mix["Service only"].append(row)
    mix_rows = []
    for label, rows in mix.items():
        value = sum((row["spend"] for row in rows), Decimal("0"))
        visits = sum(row["bills"] for row in rows)
        mix_rows.append(
            {
                "label": label,
                "customers": len(rows),
                "spend": _num(value),
                "avg_spend": _num(value / len(rows)) if rows else 0.0,
                "visits": (visits / len(rows)) if rows else 0.0,
                "avg_bill": _num(value / visits) if visits else 0.0,
                "tyres": (sum(row["tyres"] for row in rows) / len(rows)) if rows and label != "Service only" else None,
            }
        )
    bands = []
    for label, low, high in SPEND_BANDS:
        count = sum(1 for row in grouped.values() if low <= row["spend"] < high)
        bands.append({"label": label, "customers": count})
    months = []
    cursor = _add_months(_month_start(books.today), -11)
    history = (
        books.db.query(SalesBill)
        .filter(
            SalesBill.dealer_setup_id == books.workshop,
            SalesBill.bill_date >= cursor,
            SalesBill.bill_date <= books.today,
        )
        .all()
    )
    while cursor <= _month_start(books.today):
        seen = set()
        fresh = 0
        back = 0
        for bill in history:
            if bill.bill_date.year != cursor.year or bill.bill_date.month != cursor.month or bill.customer_id in seen:
                continue
            seen.add(bill.customer_id)
            first_day = first.get(bill.customer_id)
            if first_day and first_day.year == cursor.year and first_day.month == cursor.month:
                fresh += 1
            else:
                back += 1
        months.append({"label": cursor.strftime("%b"), "new": fresh, "returning": back})
        cursor = _add_months(cursor, 1)
    tyre_bills = sum(row["tyre_bills"] for row in grouped.values())
    service_bills = sum(row["service_bills"] for row in grouped.values())
    tyre_spend = sum((money(bill.tyre_amount) + money(bill.service_amount) for bill in bills if bill.tyre_count), Decimal("0"))
    service_spend = sum((money(bill.service_amount) for bill in bills if bill.tyre_count == 0), Decimal("0"))
    return {
        "customers": customers,
        "bills": len(bills),
        "new": new,
        "returning": returning,
        "returning_share": float(returning_spend / spend) if spend else 0.0,
        "returning_sales": _num(returning_spend),
        "sales": _num(spend),
        "months": months,
        "segments": [
            {
                "segment": row["segment"],
                "customers": row["customers"],
                "sales": _num(row["sales"]),
                "share": float(row["sales"] / spend) if spend else 0.0,
                "avg_spend": _num(row["sales"] / row["customers"]) if row["customers"] else 0.0,
                "returned": row["returned"] / row["customers"] if row["customers"] else 0.0,
            }
            for row in sorted(segments.values(), key=lambda item: item["sales"], reverse=True)
        ],
        "mix": mix_rows,
        "avg_spend": _num(spend / customers) if customers else 0.0,
        "avg_tyre_bill": _num(tyre_spend / tyre_bills) if tyre_bills else 0.0,
        "avg_service_bill": _num(service_spend / service_bills) if service_bills else 0.0,
        "visits": (sum(row["bills"] for row in grouped.values()) / customers) if customers else 0.0,
        "bands": bands,
        "to_call": _to_call(books),
    }


def _to_call(books: _Books) -> list[dict]:
    today = books.today
    stock = _stock_qty(books, "all", "all")
    outcomes = {
        row.call_key: row.outcome
        for row in books.db.query(AnalyticsCallLog).filter(AnalyticsCallLog.dealer_setup_id == books.workshop).all()
    }
    calls: list[dict] = []
    lost = (
        books.db.query(LostSale)
        .filter(
            LostSale.dealer_setup_id == books.workshop,
            LostSale.reason == "Size out of stock",
            LostSale.lost_on >= today - timedelta(days=75),
        )
        .all()
    )
    for row in lost:
        if stock["size"].get(row.size, 0) < row.quantity:
            continue
        key = f"back|{row.id}"
        calls.append(
            {
                "call_key": key,
                "type": "Back in stock",
                "name": row.customer_name or "Walk-in",
                "phone": row.phone,
                "vehicle": row.vehicle_no or "—",
                "size": row.size,
                "why": f"Asked for {row.quantity} × {row.size} on {row.lost_on.strftime('%-d %b')}",
                "visits": 0,
                "last_visit": row.lost_on.isoformat(),
                "outcome": outcomes.get(key),
                "sort": (0, -row.lost_on.toordinal()),
            }
        )
    bills = (
        books.db.query(SalesBill)
        .filter(SalesBill.dealer_setup_id == books.workshop)
        .order_by(SalesBill.bill_date, SalesBill.id)
        .all()
    )
    by_customer: dict[int, list[SalesBill]] = {}
    for bill in bills:
        by_customer.setdefault(bill.customer_id, []).append(bill)
    customers = {
        row.id: row
        for row in books.db.query(Customer).filter(Customer.dealer_setup_id == books.workshop).all()
    }
    listed = {row["phone"] for row in calls}
    for customer_id, rows in by_customer.items():
        customer = customers.get(customer_id)
        if customer is None:
            continue
        last = rows[-1]
        if last.condition == "Worn" and (today - last.bill_date).days <= 60:
            later = any(bill.bill_date >= last.bill_date and bill.id != last.id for bill in rows)
            if not later:
                key = f"worn|{last.id}"
                calls.append(
                    {
                        "call_key": key,
                        "type": "Tyre replacement",
                        "name": customer.name,
                        "phone": customer.mobile or "",
                        "vehicle": last.vehicle_no or "—",
                        "size": last.requirement_size,
                        "why": f"Worn tyres marked at the counter on {last.bill_date.strftime('%-d %b')}",
                        "visits": len({bill.bill_date for bill in rows}),
                        "last_visit": last.bill_date.isoformat(),
                        "outcome": outcomes.get(key),
                        "sort": (2, -last.bill_date.toordinal()),
                    }
                )
                if customer.mobile:
                    listed.add(customer.mobile)
        days = sorted({bill.bill_date for bill in rows})
        if customer.mobile in listed or len(days) < 3:
            continue
        gaps = [(days[index] - days[index - 1]).days for index in range(1, len(days))]
        usual = round(sum(gaps) / len(gaps))
        since = (today - days[-1]).days
        if usual and since > 1.5 * usual and since <= 365:
            spend = sum((money(bill.tyre_amount) + money(bill.service_amount) for bill in rows), Decimal("0"))
            avg = spend / len(rows)
            key = f"quiet|{customer.id}"
            calls.append(
                {
                    "call_key": key,
                    "type": "Gone quiet",
                    "name": customer.name,
                    "phone": customer.mobile or "",
                    "vehicle": rows[-1].vehicle_no or "—",
                    "size": rows[-1].requirement_size,
                    "why": f"Usually every {usual} days · now {since} days · about ₹{avg:,.0f} a visit",
                    "visits": len(days),
                    "last_visit": days[-1].isoformat(),
                    "outcome": outcomes.get(key),
                    "sort": (1, -float(avg)),
                    "value": float(avg),
                }
            )
    calls.sort(key=lambda row: row["sort"])
    for row in calls:
        row.pop("sort", None)
        row.pop("value", None)
    return calls


def _stock(books: _Books, period: dict, brand: str, see_cost: bool) -> dict:
    start = date.fromisoformat(period["start"])
    end = date.fromisoformat(period["end"])
    today = books.today
    locations = (
        books.db.query(Location)
        .filter(Location.id.in_(books.location_ids), Location.is_active.is_(True))
        .order_by(Location.is_main.desc(), Location.id)
        .all()
    )
    lots = (
        books.db.query(StockLot, Product)
        .join(Product, Product.id == StockLot.product_id)
        .filter(
            StockLot.dealer_setup_id == books.workshop,
            StockLot.location_id.in_(books.location_ids),
            StockLot.quantity_unsold > 0,
        )
        .all()
    )
    sold_90_rows = (
        books.db.query(StockLot.product_id, func.coalesce(func.sum(StockMovement.quantity), 0))
        .join(StockLot, StockLot.id == StockMovement.lot_id)
        .filter(
            StockMovement.dealer_setup_id == books.workshop,
            StockMovement.kind == "sale",
            StockMovement.location_id.in_(books.location_ids),
            StockMovement.occurred_on >= today - timedelta(days=90),
            StockMovement.occurred_on <= today,
        )
        .group_by(StockLot.product_id)
        .all()
    )
    sold_90 = {product_id: int(quantity) for product_id, quantity in sold_90_rows}
    skus: dict[int, dict] = {}
    tyres = 0
    value = Decimal("0")
    aged_value = Decimal("0")
    for lot, product in lots:
        code = books.brands[product.brand_id].code
        if brand != "all" and code != brand:
            continue
        row = skus.setdefault(
            product.id,
            {
                "product_id": product.id,
                "brand_code": code,
                "brand_name": books.brands[product.brand_id].name,
                "size": books.sizes.get(product.size_id, ""),
                "pattern": product.pattern,
                "locations": {location.id: 0 for location in locations},
                "total": 0,
                "value": Decimal("0"),
                "oldest_on": lot.received_on,
                "oldest_dot": lot.dot,
            },
        )
        row["locations"][lot.location_id] = row["locations"].get(lot.location_id, 0) + lot.quantity_unsold
        row["total"] += lot.quantity_unsold
        row["value"] += money(lot.unit_cost) * lot.quantity_unsold
        if lot.received_on < row["oldest_on"]:
            row["oldest_on"] = lot.received_on
            row["oldest_dot"] = lot.dot
        tyres += lot.quantity_unsold
        value += money(lot.unit_cost) * lot.quantity_unsold
        if (today - lot.received_on).days > 180:
            aged_value += money(lot.unit_cost) * lot.quantity_unsold
    sku_rows = []
    ageing = 0
    for row in skus.values():
        age = (today - row["oldest_on"]).days
        sold = sold_90.get(row["product_id"], 0)
        cover = round(row["total"] / (sold / 90)) if sold else None
        if age > 180:
            status = "Ageing"
            ageing += 1
        elif row["total"] and sold == 0:
            status = "Slow"
        elif cover is not None and cover > 120:
            status = "Overstock"
        else:
            status = "OK"
        item = {
            "product_id": row["product_id"],
            "brand_code": row["brand_code"],
            "brand_name": row["brand_name"],
            "size": row["size"],
            "pattern": row["pattern"],
            "locations": [{"id": location.id, "name": location.name, "quantity": row["locations"].get(location.id, 0)} for location in locations],
            "total": row["total"],
            "oldest_dot": row["oldest_dot"] or "—",
            "age_days": age,
            "sold_90": sold,
            "cover_days": cover,
            "status": status,
        }
        if see_cost:
            item["value"] = _num(row["value"])
        sku_rows.append(item)
    order = {"Ageing": 0, "Slow": 1, "Overstock": 2, "OK": 3}
    sku_rows.sort(key=lambda row: (order.get(row["status"], 9), -row["total"]))
    bought = (
        books.db.query(func.coalesce(func.sum(PurchaseLine.quantity), 0))
        .join(PurchaseInvoice, PurchaseInvoice.id == PurchaseLine.invoice_id)
        .join(Product, Product.id == PurchaseLine.product_id)
        .join(CatalogueBrand, CatalogueBrand.id == Product.brand_id)
        .filter(
            PurchaseInvoice.dealer_setup_id == books.workshop,
            PurchaseInvoice.invoice_date >= start,
            PurchaseInvoice.invoice_date <= end,
            PurchaseLine.location_id.in_(books.location_ids),
        )
    )
    if brand != "all":
        bought = bought.filter(CatalogueBrand.code == brand)
    bought_qty = int(bought.scalar() or 0)
    sold = (
        books.db.query(func.coalesce(func.sum(StockMovement.quantity), 0))
        .join(StockLot, StockLot.id == StockMovement.lot_id)
        .join(Product, Product.id == StockLot.product_id)
        .join(CatalogueBrand, CatalogueBrand.id == Product.brand_id)
        .filter(
            StockMovement.dealer_setup_id == books.workshop,
            StockMovement.kind == "sale",
            StockMovement.occurred_on >= start,
            StockMovement.occurred_on <= end,
            StockMovement.location_id.in_(books.location_ids),
        )
    )
    if brand != "all":
        sold = sold.filter(CatalogueBrand.code == brand)
    sold_qty = int(sold.scalar() or 0)
    lost = (
        books.db.query(LostSale)
        .filter(
            LostSale.dealer_setup_id == books.workshop,
            LostSale.reason == "Size out of stock",
            LostSale.lost_on >= start,
            LostSale.lost_on <= end,
        )
        .all()
    )
    lost_qty = sum(row.quantity for row in lost)
    lost_value = sum(row.quantity * books.size_price(row.size) for row in lost)
    hold = sum(location.rent_amount + location.power_amount + location.staff_amount + location.other_amount for location in locations)
    units = _units(books, start, end, brand, "all", "all")
    cogs = sum((unit["cogs"] for unit in units), Decimal("0"))
    true_margin = sum((unit["sales"] - unit["true_nlc"] for unit in units), Decimal("0"))
    days = max(1, period["days"])
    annual = 365 / days
    turns = (float(cogs) * annual / float(value)) if value else 0.0
    gmroi = (float(true_margin) * annual / float(value)) if value else 0.0
    brand_rows = _stock_brands(books, brand, start, end, annual, see_cost)
    payload = {
        "tyres": tyres,
        "bought": bought_qty,
        "sold": sold_qty,
        "opening_in_stock": _opening_qty(books, brand),
        "ageing": ageing,
        "locations": [{"id": location.id, "name": location.name} for location in locations],
        "skus": sku_rows,
        "brands": brand_rows if see_cost else [],
        "by_rim": _stock_groups(books, brand, start, end, see_cost, rim=True),
        "by_size": _stock_groups(books, brand, start, end, see_cost, rim=False),
        "lost_no_stock_qty": lost_qty,
        "lost_no_stock_customers": len(lost),
    }
    if see_cost:
        payload.update(
            {
                "stock_value": _num(value),
                "gmroi": gmroi,
                "turns": turns,
                "cover_days": round(365 / turns) if turns else None,
                "aged_value": _num(aged_value),
                "aged_share": float(aged_value / value) if value else 0.0,
                "lost_no_stock_value": _num(lost_value),
                "hold_cost": hold,
                "hold_per_tyre": (hold / tyres) if tyres else None,
            }
        )
    orders = _order_counts(books, start, end)
    payload["orders"] = orders
    return payload


def _opening_qty(books: _Books, brand: str) -> int:
    query = (
        books.db.query(func.coalesce(func.sum(StockLot.quantity_unsold), 0))
        .join(Product, Product.id == StockLot.product_id)
        .join(CatalogueBrand, CatalogueBrand.id == Product.brand_id)
        .filter(
            StockLot.dealer_setup_id == books.workshop,
            StockLot.source == "opening",
            StockLot.location_id.in_(books.location_ids),
        )
    )
    if brand != "all":
        query = query.filter(CatalogueBrand.code == brand)
    return int(query.scalar() or 0)


def _stock_brands(books: _Books, brand: str, start: date, end: date, annual: float, see_cost: bool) -> list[dict]:
    if not see_cost:
        return []
    snapshot = _stock_snapshot(books, brand)
    qty = _stock_qty(books, brand, "all")
    units = _units(books, start, end, brand, "all", "all")
    cogs: dict[str, Decimal] = {}
    margin: dict[str, Decimal] = {}
    sold: dict[str, int] = {}
    for unit in units:
        cogs[unit["brand_code"]] = cogs.get(unit["brand_code"], Decimal("0")) + unit["cogs"]
        margin[unit["brand_code"]] = margin.get(unit["brand_code"], Decimal("0")) + (unit["sales"] - unit["true_nlc"])
        sold[unit["brand_code"]] = sold.get(unit["brand_code"], 0) + unit["quantity"]
    bought_rows = (
        books.db.query(CatalogueBrand.code, func.coalesce(func.sum(PurchaseLine.quantity), 0))
        .join(Product, Product.brand_id == CatalogueBrand.id)
        .join(PurchaseLine, PurchaseLine.product_id == Product.id)
        .join(PurchaseInvoice, PurchaseInvoice.id == PurchaseLine.invoice_id)
        .filter(
            PurchaseInvoice.dealer_setup_id == books.workshop,
            PurchaseInvoice.invoice_date >= start,
            PurchaseInvoice.invoice_date <= end,
        )
        .group_by(CatalogueBrand.code)
        .all()
    )
    bought = {code: int(quantity) for code, quantity in bought_rows}
    aged = _aged_by_brand(books, brand)
    codes = set(snapshot["brand"]) | set(qty["brand"]) | set(sold) | set(bought)
    rows = []
    for code in codes:
        if brand != "all" and code != brand:
            continue
        held = snapshot["brand"].get(code, 0.0)
        turns = (float(cogs.get(code, 0)) * annual / held) if held else 0.0
        rows.append(
            {
                "brand_code": code,
                "brand_name": books.brand_by_code[code].name if code in books.brand_by_code else code,
                "tyres": qty["brand"].get(code, 0),
                "value": held,
                "cover_days": round(365 / turns) if turns else None,
                "turns": turns,
                "gmroi": (float(margin.get(code, 0)) * annual / held) if held else 0.0,
                "aged_value": aged.get(code, 0.0),
                "bought_minus_sold": bought.get(code, 0) - sold.get(code, 0),
            }
        )
    rows.sort(key=lambda row: row["value"], reverse=True)
    return rows


def _aged_by_brand(books: _Books, brand: str) -> dict[str, float]:
    lots = (
        books.db.query(StockLot, Product)
        .join(Product, Product.id == StockLot.product_id)
        .filter(
            StockLot.dealer_setup_id == books.workshop,
            StockLot.location_id.in_(books.location_ids),
            StockLot.quantity_unsold > 0,
        )
        .all()
    )
    totals: dict[str, float] = {}
    for lot, product in lots:
        if (books.today - lot.received_on).days <= 180:
            continue
        code = books.brands[product.brand_id].code
        if brand != "all" and code != brand:
            continue
        totals[code] = totals.get(code, 0.0) + float(money(lot.unit_cost) * lot.quantity_unsold)
    return totals


def _stock_groups(books: _Books, brand: str, start: date, end: date, see_cost: bool, rim: bool) -> list[dict]:
    snapshot_qty = {}
    snapshot_val = {}
    lots = (
        books.db.query(StockLot, Product)
        .join(Product, Product.id == StockLot.product_id)
        .filter(
            StockLot.dealer_setup_id == books.workshop,
            StockLot.location_id.in_(books.location_ids),
            StockLot.quantity_unsold > 0,
        )
        .all()
    )
    for lot, product in lots:
        code = books.brands[product.brand_id].code
        if brand != "all" and code != brand:
            continue
        size = books.sizes.get(product.size_id, "")
        key = f"{rim_of(size)}″" if rim and rim_of(size) else size
        snapshot_qty[key] = snapshot_qty.get(key, 0) + lot.quantity_unsold
        snapshot_val[key] = snapshot_val.get(key, 0.0) + float(money(lot.unit_cost) * lot.quantity_unsold)
    units = _units(books, start, end, brand, "all", "all")
    sold: dict[str, int] = {}
    for unit in units:
        key = f"{rim_of(unit['size'])}″" if rim and rim_of(unit["size"]) else unit["size"]
        sold[key] = sold.get(key, 0) + unit["quantity"]
    lost_rows = (
        books.db.query(LostSale)
        .filter(
            LostSale.dealer_setup_id == books.workshop,
            LostSale.reason == "Size out of stock",
            LostSale.lost_on >= start,
            LostSale.lost_on <= end,
        )
        .all()
    )
    lost_qty: dict[str, int] = {}
    lost_val: dict[str, float] = {}
    for row in lost_rows:
        key = f"{rim_of(row.size)}″" if rim and rim_of(row.size) else row.size
        lost_qty[key] = lost_qty.get(key, 0) + row.quantity
        lost_val[key] = lost_val.get(key, 0.0) + row.quantity * books.size_price(row.size)
    days = max(1, (end - start).days + 1)
    keys = set(snapshot_qty) | set(sold) | set(lost_qty)
    rows = []
    for key in keys:
        qty = snapshot_qty.get(key, 0)
        pace = sold.get(key, 0) / days
        item = {
            "label": key,
            "tyres": qty,
            "sold": sold.get(key, 0),
            "lost_qty": lost_qty.get(key, 0),
            "cover_days": round(qty / pace) if pace else None,
        }
        if see_cost:
            item["value"] = snapshot_val.get(key, 0.0)
            item["lost_value"] = lost_val.get(key, 0.0)
        rows.append(item)
    if rim:
        rows.sort(key=lambda row: int(str(row["label"]).rstrip("″") or 0))
    else:
        rows.sort(key=lambda row: (row["sold"], row["tyres"]), reverse=True)
    return rows


def _order_counts(books: _Books, start: date, end: date) -> dict:
    purchase = (
        books.db.query(PurchaseOrder)
        .filter(
            PurchaseOrder.dealer_setup_id == books.workshop,
            PurchaseOrder.created_at >= start,
        )
        .all()
    )
    # created_at is a timestamp; compare on the workshop date.
    placed = 0
    received = 0
    outstanding = Decimal("0")
    for order in purchase:
        day = order.created_at.astimezone(WORKSHOP_ZONE).date()
        if not _in_range(day, start, end):
            continue
        placed += 1
        if order.status == "Received":
            received += 1
        if order.status != "Cancelled":
            outstanding += money(order.total_amount) - money(order.paid_amount)
    sales = books.db.query(SalesOrder).filter(SalesOrder.dealer_setup_id == books.workshop).all()
    sales_placed = 0
    sales_fulfilled = 0
    for order in sales:
        day = order.created_at.astimezone(WORKSHOP_ZONE).date()
        if not _in_range(day, start, end):
            continue
        sales_placed += 1
        if order.status == "Delivered":
            sales_fulfilled += 1
    return {
        "purchase_placed": placed,
        "purchase_received": received,
        "purchase_outstanding": _num(outstanding),
        "customer_placed": sales_placed,
        "customer_fulfilled": sales_fulfilled,
    }


def _service(books: _Books, period: dict) -> dict:
    start = date.fromisoformat(period["start"])
    end = date.fromisoformat(period["end"])
    bills = (
        books.db.query(SalesBill)
        .filter(
            SalesBill.dealer_setup_id == books.workshop,
            SalesBill.bill_date >= start,
            SalesBill.bill_date <= end,
        )
        .all()
    )
    services = (
        books.db.query(SalesBillService).filter(SalesBillService.bill_id.in_([row.id for row in bills] or [-1])).all()
        if bills
        else []
    )
    lines = books.db.query(SalesBillLine).filter(SalesBillLine.bill_id.in_([row.id for row in bills] or [-1])).all() if bills else []
    brand_of: dict[int, str] = {}
    name_of: dict[int, str] = {}
    for line in lines:
        brand_of.setdefault(line.bill_id, line.brand_code)
        name_of.setdefault(line.bill_id, line.brand_name)
    paid = [row for row in services if not row.free]
    free = [row for row in services if row.free]
    revenue = sum((money(row.amount) for row in paid), Decimal("0"))
    free_value = sum((money(row.rate) * row.quantity for row in free), Decimal("0"))
    four = [bill for bill in bills if bill.tyre_count >= 4]
    four_free = sum(
        (money(row.rate) * row.quantity for row in free if row.free_reason == "With 4 tyres"),
        Decimal("0"),
    )
    by_reason: dict[str, dict] = {}
    for row in free:
        item = by_reason.setdefault(row.free_reason or "Given free", {"reason": row.free_reason or "Given free", "jobs": 0, "value": 0.0})
        item["jobs"] += 1
        item["value"] += float(money(row.rate) * row.quantity)
    by_brand: dict[str, dict] = {}
    for row in free:
        code = brand_of.get(row.bill_id, "")
        if not code:
            continue
        item = by_brand.setdefault(code, {"brand_code": code, "brand_name": name_of.get(row.bill_id, code), "value": 0.0})
        item["value"] += float(money(row.rate) * row.quantity)
    by_service: dict[str, dict] = {}
    for row in services:
        item = by_service.setdefault(row.name, {"service": row.name, "charged": 0.0, "free": 0.0})
        if row.free:
            item["free"] += float(money(row.rate) * row.quantity)
        else:
            item["charged"] += float(money(row.amount))
    prior_start = _shift_year(start)
    prior_end = _shift_year(end)
    prior = (
        books.db.query(func.coalesce(func.sum(SalesBill.service_amount), 0))
        .filter(
            SalesBill.dealer_setup_id == books.workshop,
            SalesBill.bill_date >= prior_start,
            SalesBill.bill_date <= prior_end,
        )
        .scalar()
    )
    return {
        "revenue": _num(revenue),
        "prior_revenue": _num(prior) if prior else None,
        "paid_jobs": len(paid),
        "paid_value": _num(revenue),
        "free_jobs": len(free),
        "free_value": _num(free_value),
        "four_tyre_bills": len(four),
        "four_tyre_free": _num(four_free),
        "jobs": len(services),
        "by_reason": sorted(by_reason.values(), key=lambda row: row["value"], reverse=True),
        "by_brand": sorted(by_brand.values(), key=lambda row: row["value"], reverse=True),
        "by_service": list(by_service.values()),
    }


def _complaints(books: _Books, period: dict) -> dict:
    start = date.fromisoformat(period["start"])
    end = date.fromisoformat(period["end"])
    rows = (
        books.db.query(Complaint)
        .filter(
            Complaint.dealer_setup_id == books.workshop,
            Complaint.complained_on >= start,
            Complaint.complained_on <= end,
        )
        .all()
    )
    return {
        "count": len(rows),
        "open": sum(1 for row in rows if row.status != "Resolved"),
        "resolved": sum(1 for row in rows if row.status == "Resolved"),
    }


def read_analytics(
    db: Session,
    actor: User,
    *,
    tab: str | None,
    period: str,
    start: date | None,
    end: date | None,
    brand: str,
    size: str,
    weekday: str,
) -> dict:
    scope = _scope(actor)
    if scope not in {"full", "stock"}:
        raise AuthFailure(403, "You can't open this.")
    chosen = tab or _default_tab(actor)
    if chosen not in TABS:
        raise AuthFailure(422, "Choose an Analytics tab.")
    if scope == "stock" and chosen != "stock":
        raise AuthFailure(403, "You can't open this.")
    if weekday != "all" and weekday not in WEEKDAYS:
        raise AuthFailure(422, "Choose a day of the week.")
    today = workshop_today()
    window = resolve_period(period, start, end, today)
    books = _Books(db, actor, today)
    see_cost = _see_cost(actor)
    payload = {
        "tab": chosen,
        "period": window,
        "see_cost": see_cost,
        "scope": scope,
        "filters": {"brand": brand, "size": size, "weekday": weekday},
        "brands": [{"code": row.code, "name": row.name} for row in books.brands.values()],
        "sizes": sorted(set(books.sizes.values())),
        "empty": False,
    }
    if chosen == "profit":
        payload["profit"] = _profit(books, window, brand, see_cost)
        payload["empty"] = payload["profit"]["totals"]["units"] == 0 and not payload["profit"]["schemes"]
    elif chosen == "sales":
        payload["sales"] = _sales(books, window, brand, size, weekday, see_cost)
        payload["empty"] = payload["sales"]["tyres"] == 0 and not payload["sales"]["lost"]
    elif chosen == "customers":
        payload["customers"] = _customers(books, window)
        payload["complaints"] = _complaints(books, window)
        payload["empty"] = payload["customers"]["customers"] == 0 and not payload["customers"]["to_call"]
    elif chosen == "stock":
        payload["stock"] = _stock(books, window, brand, see_cost)
        payload["empty"] = payload["stock"]["tyres"] == 0 and payload["stock"]["bought"] == 0
    else:
        payload["service"] = _service(books, window)
        payload["empty"] = payload["service"]["jobs"] == 0
    return payload


def log_call(db: Session, actor: User, call_key: str, outcome: str) -> dict:
    if actor.role not in FULL_TABS:
        raise AuthFailure(403, "You can't open this.")
    if outcome not in CALL_OUTCOMES:
        raise AuthFailure(422, "Choose a call outcome.")
    key = call_key.strip()
    if not key:
        raise AuthFailure(422, "Choose a customer to call.")
    row = (
        db.query(AnalyticsCallLog)
        .filter(AnalyticsCallLog.dealer_setup_id == actor.dealer_setup_id, AnalyticsCallLog.call_key == key)
        .one_or_none()
    )
    if row is None:
        row = AnalyticsCallLog(
            dealer_setup_id=actor.dealer_setup_id,
            call_key=key,
            outcome=outcome,
            actor_user_id=actor.id,
        )
        db.add(row)
    else:
        row.outcome = outcome
        row.actor_user_id = actor.id
    db.commit()
    return {"call_key": key, "outcome": outcome}
