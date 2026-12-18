"""Dashboard figures from stock, supplier invoices, schemes, bills, and complaints."""

from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth.locations import visible_location_ids
from app.auth.permissions import capabilities_for
from app.models.access import Location, User
from app.models.billing import Complaint, CustomerPayment, SalesBill
from app.models.inventory import PurchaseInvoice, PurchaseLine, StockLot
from app.models.products import BrandDiscount, CatalogueBrand, PriceVersion, Product, Scheme, TyreSize
from app.models.settings import BusinessProfile, Supplier
from app.services.inventory import money, purchase_measure
from app.services.products_admin import _scheme_item
from app.utils.dates import workshop_today

_GSTIN = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
_MON = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_SETUP = (
    ("biz", "Business details"),
    ("locs", "Stores & godowns"),
    ("sup", "Suppliers"),
    ("users", "Staff & roles"),
)


def short_money(value: float | Decimal | int) -> str:
    amount = float(value)
    sign = "−₹" if amount < 0 else "₹"
    absolute = abs(amount)
    if absolute >= 10_000_000:
        return f"{sign}{absolute / 10_000_000:.2f} Cr"
    if absolute >= 100_000:
        return f"{sign}{absolute / 100_000:.1f} L"
    if absolute >= 1_000:
        return f"{sign}{absolute / 1_000:.1f}k"
    return f"{sign}{round(absolute)}"


def _inr(value: float) -> str:
    sign = "−₹" if value < 0 else "₹"
    return sign + f"{round(abs(value)):,}"


def _day_label(day: date) -> str:
    return f"{day.day:02d} {_MON[day.month - 1]} {str(day.year)[2:]}"


def _add_months(year: int, month: int, delta: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def _next_day(year: int, month: int, day: int) -> date:
    next_year, next_month = _add_months(year, month, 1)
    return date(next_year, next_month, day)


def gst_next(today: date, filing: str) -> list[dict[str, object]]:
    """Next GST dates, using the same monthly and quarterly rules as the HTML."""
    periods: list[dict[str, object]] = []
    if filing == "Quarterly":
        month_index = today.month - 1
        start_index = month_index - ((month_index + 9) % 3)
        for step in range(6):
            start_year, start_month = _add_months(today.year, start_index + 1, -3 * step)
            end_year, end_month = _add_months(start_year, start_month, 2)
            periods.append(
                {
                    "name": f"{_MONTHS[start_month - 1]} – {_MONTHS[end_month - 1]} {end_year}",
                    "year": end_year,
                    "month_end": end_month,
                    "month_start": start_month,
                    "year_start": start_year,
                }
            )
    else:
        for step in range(12):
            year, month = _add_months(today.year, today.month, -step)
            periods.append(
                {
                    "name": f"{_MONTHS[month - 1]} {year}",
                    "year": year,
                    "month_end": month,
                    "month_start": month,
                    "year_start": year,
                }
            )
    dues: list[dict[str, object]] = []
    for period in periods[:3]:
        if filing == "Quarterly":
            for offset in (0, 1):
                year, month = _add_months(int(period["year_start"]), int(period["month_start"]), offset)
                due_year, due_month = _add_months(year, month, 1)
                dues.append(
                    {
                        "form": "Tax payment (PMT-06)",
                        "period": f"{_MONTHS[month - 1]} {year}",
                        "due": date(due_year, due_month, 25),
                    }
                )
            dues.append(
                {
                    "form": "GSTR-1",
                    "period": str(period["name"]),
                    "due": _next_day(int(period["year"]), int(period["month_end"]), 13),
                }
            )
            dues.append(
                {
                    "form": "GSTR-3B and tax",
                    "period": str(period["name"]),
                    "due": _next_day(int(period["year"]), int(period["month_end"]), 22),
                }
            )
        else:
            dues.append(
                {
                    "form": "GSTR-1",
                    "period": str(period["name"]),
                    "due": _next_day(int(period["year"]), int(period["month_end"]), 11),
                }
            )
            dues.append(
                {
                    "form": "GSTR-3B and tax",
                    "period": str(period["name"]),
                    "due": _next_day(int(period["year"]), int(period["month_end"]), 20),
                }
            )
    upcoming = [row for row in dues if row["due"] >= today]
    upcoming.sort(key=lambda row: row["due"])
    return [
        {
            "form": row["form"],
            "period": row["period"],
            "due": row["due"].isoformat(),
            "due_label": _day_label(row["due"]),
        }
        for row in upcoming[:2]
    ]


def _profile(db: Session, workshop_id: int) -> BusinessProfile | None:
    return db.query(BusinessProfile).filter(BusinessProfile.dealer_setup_id == workshop_id).one_or_none()


def _setup(db: Session, actor: User) -> dict[str, object] | None:
    if actor.role != "owner":
        return None
    profile = _profile(db, actor.dealer_setup_id)
    address = (profile.address if profile is not None else "").strip()
    phone = (profile.phone if profile is not None else "").strip()
    gstin = (profile.gstin if profile is not None else "").strip()
    business_ok = bool(address) and address != "Shop address, City, PIN" and bool(phone) and bool(_GSTIN.fullmatch(gstin))
    locations = (
        db.query(func.count(Location.id))
        .filter(Location.dealer_setup_id == actor.dealer_setup_id, Location.is_active.is_(True))
        .scalar()
    )
    lots = (
        db.query(func.count(StockLot.id))
        .filter(StockLot.dealer_setup_id == actor.dealer_setup_id)
        .scalar()
    )
    stores_ok = int(locations or 0) > 0 and int(lots or 0) > 0
    suppliers = (
        db.query(func.count(Supplier.id)).filter(Supplier.dealer_setup_id == actor.dealer_setup_id).scalar()
    )
    users = db.query(func.count(User.id)).filter(User.dealer_setup_id == actor.dealer_setup_id, User.is_active.is_(True)).scalar()
    checks = {
        "biz": business_ok,
        "locs": stores_ok,
        "sup": int(suppliers or 0) > 0,
        "users": int(users or 0) > 1,
    }
    done = sum(1 for ok in checks.values() if ok)
    if done == 4:
        return None
    next_tab = next(key for key, _label in _SETUP if not checks[key])
    return {"done": done, "total": 4, "next": next_tab}


def _visible_invoices(db: Session, actor: User) -> list[PurchaseInvoice]:
    visible = set(visible_location_ids(db, actor))
    invoices = (
        db.query(PurchaseInvoice)
        .filter(PurchaseInvoice.dealer_setup_id == actor.dealer_setup_id)
        .order_by(PurchaseInvoice.due_date, PurchaseInvoice.id)
        .all()
    )
    if not invoices:
        return []
    lines = db.query(PurchaseLine).filter(PurchaseLine.invoice_id.in_([row.id for row in invoices])).all()
    by_invoice: dict[int, list[PurchaseLine]] = {}
    for line in lines:
        by_invoice.setdefault(line.invoice_id, []).append(line)
    kept = []
    for invoice in invoices:
        own = by_invoice.get(invoice.id, [])
        if not own or any(line.location_id not in visible for line in own):
            continue
        kept.append(invoice)
    return kept


def _stock(db: Session, actor: User) -> tuple[int, float]:
    visible = visible_location_ids(db, actor)
    if not visible:
        return 0, 0.0
    row = (
        db.query(
            func.coalesce(func.sum(StockLot.quantity_unsold), 0),
            func.coalesce(func.sum(StockLot.quantity_unsold * StockLot.unit_cost), 0),
        )
        .filter(StockLot.dealer_setup_id == actor.dealer_setup_id, StockLot.location_id.in_(visible))
        .one()
    )
    return int(row[0] or 0), float(money(row[1] or 0))


def _schemes(db: Session, actor: User, today: date) -> list[dict]:
    brands = {
        row.id: row
        for row in db.query(CatalogueBrand).filter(CatalogueBrand.dealer_setup_id == actor.dealer_setup_id).all()
    }
    items = []
    for row in db.query(Scheme).filter(Scheme.dealer_setup_id == actor.dealer_setup_id).all():
        brand = brands.get(row.brand_id)
        if brand is None:
            continue
        achieved = purchase_measure(db, actor.dealer_setup_id, row.brand_id, row.target_type, row.starts_on, row.ends_on)
        item = _scheme_item(row, brand, today, achieved)
        item["brand_color"] = brand.color
        items.append(item)
    return items


def _target_label(scheme: dict, amount: float) -> str:
    if scheme["target_type"] == "Tyres":
        count = round(amount)
        return f"{count} tyre" if count == 1 else f"{count} tyres"
    return short_money(amount)


def _scheme_rows(schemes: list[dict]) -> list[dict[str, object]]:
    open_targets = [row for row in schemes if not row["closed"] and not row["hit"]]
    open_targets.sort(key=lambda row: (row["days_left"], row["on_pace"]))
    rows = []
    for scheme in open_targets:
        progress = min(1.0, float(scheme["progress"]))
        left = int(scheme["days_left"])
        on_pace = float(scheme["on_pace"]) >= 1
        weekly = float(scheme["remaining"]) / max(1, left / 7)
        projected = float(scheme["on_pace"]) * float(scheme["target"])
        gap = max(0.0, float(scheme["target"]) - projected)
        bar = "" if on_pace else ("red" if left < 20 else "amber")
        rows.append(
            {
                "id": scheme["id"],
                "brand_code": scheme["brand_code"],
                "brand_color": scheme["brand_color"],
                "name": scheme["name"],
                "period": scheme["period"],
                "gift": scheme["gift"],
                "progress": progress,
                "progress_label": f"{round(progress * 100)}% of {_target_label(scheme, float(scheme['target']))}",
                "remaining_label": _target_label(scheme, float(scheme["remaining"])),
                "days_left": left,
                "weekly_label": _target_label(scheme, weekly),
                "stake_label": _inr(float(scheme["if_hit"])),
                "on_pace": on_pace,
                "pace_label": "Will reach" if on_pace else f"Short by {_target_label(scheme, gap)}",
                "bar": bar,
            }
        )
    return rows


def _reminders(db: Session, actor: User, today: date, schemes: list[dict], invoices: list[PurchaseInvoice]) -> list[dict]:
    groups: list[dict] = []
    visible = visible_location_ids(db, actor)
    aged_before = today - timedelta(days=180)
    lots = (
        db.query(StockLot, Product, CatalogueBrand, TyreSize)
        .join(Product, Product.id == StockLot.product_id)
        .join(CatalogueBrand, CatalogueBrand.id == Product.brand_id)
        .join(TyreSize, TyreSize.id == Product.size_id)
        .filter(
            StockLot.dealer_setup_id == actor.dealer_setup_id,
            StockLot.location_id.in_(visible or [-1]),
            StockLot.quantity_unsold > 0,
        )
        .all()
    )
    by_product: dict[int, dict] = {}
    for lot, product, brand, size in lots:
        bucket = by_product.setdefault(
            product.id,
            {"brand": brand.name, "size": size.label, "old_qty": 0, "old_value": 0.0, "qty": 0},
        )
        bucket["qty"] += lot.quantity_unsold
        if lot.received_on <= aged_before:
            bucket["old_qty"] += lot.quantity_unsold
            bucket["old_value"] += float(money(Decimal(lot.quantity_unsold) * lot.unit_cost))
    slow = [row for row in by_product.values() if row["old_qty"] > 0]
    slow.sort(key=lambda row: row["old_value"], reverse=True)
    if slow:
        total = sum(row["old_value"] for row in slow)
        rows = []
        for row in slow[:3]:
            rows.append(
                {
                    "text": f"{row['brand']} {row['size']} · {row['old_qty']} old of {row['qty']} in stock",
                    "note": "No sales recorded yet",
                    "note_alert": True,
                    "value": short_money(row["old_value"]),
                    "action": None,
                }
            )
        footer = []
        if len(slow) > 3:
            footer.append({"label": f"+ {len(slow) - 3} more products", "to": "/analytics"})
            footer.append({"label": "Stock →", "to": "/analytics"})
        groups.append(
            {
                "title": "Overstock",
                "tone": "purple",
                "icon": "box",
                "subtitle": f"{short_money(total)} over 6 months old · sales pace is not recorded yet",
                "rows": rows,
                "footer": footer,
            }
        )

    risk = [row for row in schemes if not row["closed"] and not row["hit"] and float(row["on_pace"]) < 1]
    risk.sort(key=lambda row: (row["days_left"], -float(row["if_hit"])))
    unpaid = [row for row in schemes if row["closed"] and float(row["to_come"]) > 0.5]
    ending = (
        db.query(BrandDiscount, CatalogueBrand)
        .join(CatalogueBrand, CatalogueBrand.id == BrandDiscount.brand_id)
        .filter(
            BrandDiscount.dealer_setup_id == actor.dealer_setup_id,
            BrandDiscount.kind == "pd",
            BrandDiscount.value > 0,
            BrandDiscount.ends_on.is_not(None),
            BrandDiscount.ends_on >= today,
            BrandDiscount.ends_on <= today + timedelta(days=15),
        )
        .all()
    )
    if risk or unpaid or ending:
        stake = sum(float(row["if_hit"]) for row in risk)
        rows = []
        for scheme in risk[:3]:
            rows.append(
                {
                    "text": f"{scheme['name']}: buy {_target_label(scheme, float(scheme['remaining']))} in {scheme['days_left']} days",
                    "note": "",
                    "note_alert": False,
                    "value": short_money(float(scheme["if_hit"])),
                    "action": None,
                }
            )
        for scheme in unpaid:
            rows.append(
                {
                    "text": f"Payout not received · {scheme['name']}",
                    "note": "",
                    "note_alert": True,
                    "value": short_money(float(scheme["to_come"])),
                    "action": None,
                }
            )
        for discount, brand in ending:
            left = (discount.ends_on - today).days
            rows.append(
                {
                    "text": f"{brand.name} {discount.name} ends in {left} days",
                    "note": "",
                    "note_alert": False,
                    "value": "",
                    "action": None,
                }
            )
        groups.append(
            {
                "title": "Scheme completion",
                "tone": "accent",
                "icon": "gift",
                "subtitle": f"{len(risk)} targets short at this pace · {short_money(stake)} at risk",
                "rows": rows,
                "footer": [{"label": "All schemes →", "to": "/products?tab=sch"}],
            }
        )

    due = []
    suppliers = {
        row.id: row.name
        for row in db.query(Supplier).filter(Supplier.dealer_setup_id == actor.dealer_setup_id).all()
    }
    for invoice in invoices:
        balance = float(money(invoice.total_amount - invoice.paid_amount))
        if balance < 1:
            continue
        if invoice.due_date <= today + timedelta(days=7):
            due.append((invoice, balance))
    due.sort(key=lambda item: item[0].due_date)
    if due:
        payable = sum(balance for _invoice, balance in due)
        rows = []
        for invoice, balance in due[:2]:
            name = suppliers.get(invoice.supplier_id, "Supplier").split(" ·")[0]
            rows.append(
                {
                    "text": f"Pay: {name} · due {_day_label(invoice.due_date)}",
                    "note": "",
                    "note_alert": False,
                    "value": short_money(balance),
                    "action": {"label": "Record", "to": "/inward?tab=inv"},
                }
            )
        groups.append(
            {
                "title": "Payments",
                "tone": "red",
                "icon": "rupee",
                "subtitle": f"{short_money(payable)} to pay in 7 days",
                "rows": rows,
                "footer": [{"label": "All supplier invoices →", "to": "/inward?tab=inv"}],
            }
        )

    upcoming = (
        db.query(PriceVersion, CatalogueBrand)
        .join(CatalogueBrand, CatalogueBrand.id == PriceVersion.brand_id)
        .filter(
            PriceVersion.dealer_setup_id == actor.dealer_setup_id,
            PriceVersion.effective_on > today,
            PriceVersion.effective_on <= today + timedelta(days=90),
        )
        .order_by(PriceVersion.effective_on, PriceVersion.id)
        .all()
    )
    if upcoming:
        rows = []
        for version, brand in upcoming[:3]:
            rows.append(
                {
                    "text": f"{brand.name} price list from {_day_label(version.effective_on)}",
                    "note": "The price change is not stored as a percent, so the buy-ahead figure is not calculated here.",
                    "note_alert": False,
                    "value": "",
                    "action": {"label": "Plan purchase →", "to": "/simulation"},
                }
            )
        groups.append(
            {
                "title": "Price change coming",
                "tone": "amber",
                "icon": "rupee",
                "subtitle": "plan purchases before the new price starts",
                "rows": rows,
                "footer": [],
            }
        )
    return groups


def read_dashboard(db: Session, actor: User) -> dict[str, object]:
    today = workshop_today()
    caps = capabilities_for(actor.role)
    see_cost = bool(caps["see_cost"])
    quantity, stock_value = _stock(db, actor)
    invoices = _visible_invoices(db, actor)
    open_invoices = []
    for invoice in invoices:
        balance = float(money(invoice.total_amount - invoice.paid_amount))
        if balance >= 1:
            open_invoices.append((invoice, balance))
    overdue = sum(balance for invoice, balance in open_invoices if invoice.due_date < today)
    due_total = sum(balance for _invoice, balance in open_invoices)
    schemes = _schemes(db, actor, today)
    profile = _profile(db, actor.dealer_setup_id)
    filing = profile.gst_filing if profile is not None and profile.gst_filing in {"Monthly", "Quarterly"} else "Monthly"
    gst_items = gst_next(today, filing)
    gst = None
    if gst_items:
        first_due = date.fromisoformat(str(gst_items[0]["due"]))
        days = (first_due - today).days
        gst = {"items": gst_items, "days": days, "soon": days <= 7}

    stock_detail = (
        f"{quantity} tyres at landing cost" if see_cost else "Stock value is hidden for this role"
    )
    month_start = date(today.year, today.month, 1)
    fy_start = date(today.year if today.month >= 4 else today.year - 1, 4, 1)
    bills = db.query(SalesBill).filter(SalesBill.dealer_setup_id == actor.dealer_setup_id).all()
    month_bills = [bill for bill in bills if bill.bill_date >= month_start]
    fy_bills = [bill for bill in bills if bill.bill_date >= fy_start]
    month_sales = float(money(sum((bill.total_amount for bill in month_bills), Decimal("0"))))
    fy_sales = float(money(sum((bill.total_amount for bill in fy_bills), Decimal("0"))))
    month_tyres = sum(bill.tyre_count for bill in month_bills)
    receipts = (
        db.query(func.coalesce(func.sum(CustomerPayment.amount), 0))
        .join(SalesBill, SalesBill.id == CustomerPayment.bill_id)
        .filter(SalesBill.dealer_setup_id == actor.dealer_setup_id, CustomerPayment.paid_on >= month_start)
        .scalar()
    )
    service_revenue = float(money(sum((bill.service_amount for bill in month_bills), Decimal("0"))))
    customers = len({bill.customer_id for bill in month_bills})
    vehicles = len({bill.vehicle_no for bill in month_bills if bill.vehicle_no and bill.service_only})
    open_complaints = (
        db.query(func.count(Complaint.id))
        .filter(Complaint.dealer_setup_id == actor.dealer_setup_id, Complaint.status == "Open")
        .scalar()
        or 0
    )
    complaint_rows = db.query(func.count(Complaint.id)).filter(Complaint.dealer_setup_id == actor.dealer_setup_id).scalar() or 0
    kpis = [
        {
            "label": "Sales this month",
            "value": short_money(month_sales) if bills else None,
            "detail": f"{month_tyres} tyres" if bills else "No bills recorded yet",
            "available": bool(bills),
            "to": "/analytics",
            "icon": "tyre",
            "tone": "accent",
        },
        {
            "label": "Sales this FY",
            "value": short_money(fy_sales) if bills else None,
            "detail": f"{sum(bill.tyre_count for bill in fy_bills)} tyres" if bills else "No bills recorded yet",
            "available": bool(bills),
            "to": "/analytics",
            "icon": "repeat",
            "tone": "amber",
        },
        {
            "label": "Received this month",
            "value": short_money(float(receipts or 0)) if bills else None,
            "detail": "Paid on bills this month" if bills else "No receipts recorded yet",
            "available": bool(bills),
            "to": "/",
            "icon": "rupee",
            "tone": "accent",
        },
        {
            "label": "Due to us",
            "value": None,
            "detail": "No credit bills recorded yet",
            "available": False,
            "to": "/",
            "icon": "users",
            "tone": "purple",
        },
        {
            "label": "Due by us",
            "value": short_money(due_total) if caps["see_supplier_bills"] else None,
            "detail": (
                f"{short_money(overdue)} overdue · {len(open_invoices)} supplier invoices"
                if caps["see_supplier_bills"]
                else "Supplier bills are hidden for this role"
            ),
            "available": bool(caps["see_supplier_bills"]),
            "to": "/inward?tab=inv",
            "icon": "truck",
            "tone": "amber",
            "alert": bool(caps["see_supplier_bills"] and overdue),
        },
        {
            "label": "Service revenue",
            "value": short_money(service_revenue) if bills else None,
            "detail": "Charged services this month" if bills else "No service bills recorded yet",
            "available": bool(bills),
            "to": "/analytics",
            "icon": "rupee",
            "tone": "purple",
        },
        {
            "label": "Stock value",
            "value": short_money(stock_value) if see_cost else None,
            "detail": stock_detail,
            "available": see_cost,
            "to": "/analytics",
            "icon": "box",
            "tone": "accent",
        },
        {
            "label": "Customers this month",
            "value": str(customers) if bills else None,
            "detail": "Customers billed this month" if bills else "No bills recorded yet",
            "available": bool(bills),
            "to": "/analytics",
            "icon": "users",
            "tone": "purple",
        },
        {
            "label": "Vehicles serviced",
            "value": str(vehicles) if bills else None,
            "detail": "Service-only visits this month" if bills else "No service visits recorded yet",
            "available": bool(bills),
            "to": "/analytics",
            "icon": "wrench",
            "tone": "slate",
        },
        {
            "label": "Open complaints",
            "value": str(open_complaints) if complaint_rows else None,
            "detail": "not yet sent to the brand" if complaint_rows else "No complaints recorded yet",
            "available": bool(complaint_rows),
            "to": "/complaints",
            "icon": "alert",
            "tone": "slate",
        },
    ]
    return {
        "see_cost": see_cost,
        "setup": _setup(db, actor),
        "kpis": kpis,
        "gst": gst,
        "reminders": _reminders(db, actor, today, schemes, invoices),
        "schemes": _scheme_rows(schemes),
    }
