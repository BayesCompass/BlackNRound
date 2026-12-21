"""Deterministic customer purchase facts, insights, and recommendations.

Facts come from saved workshop records and the current catalogue. Insight and
recommendation text only restates those facts. This module does not estimate
replacement timing, warranty, or tyre condition, and it does not write bills
or stock.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date

from sqlalchemy.orm import Session

from app.auth.errors import AuthFailure
from app.auth.permissions import capabilities_for
from app.models.access import User
from app.models.billing import Customer, SalesBill, SalesBillLine, SalesBillService, Vehicle
from app.models.products import CatalogueBrand, FreeServiceRule, Product, ServicePrice, TyreSize
from app.services.billing_admin import _BILL_SERVICES, _follow_up_free, _price_or_none, _reg_key, _visible_stock
from app.utils.dates import workshop_today


def customer_purchase_profile(db: Session, actor: User, customer_id: int) -> dict:
    """Return saved purchase facts for one customer in the signed-in workshop."""
    customer, bills, lines, services, vehicles = _load_customer_records(db, actor, customer_id)
    lines_by_bill: dict[int, list[SalesBillLine]] = defaultdict(list)
    for line in lines:
        lines_by_bill[line.bill_id].append(line)

    tyre_bills = [bill for bill in bills if lines_by_bill.get(bill.id)]
    first_bill = bills[-1] if bills else None
    latest_bill = bills[0] if bills else None
    span_days = 0
    if first_bill is not None and latest_bill is not None:
        span_days = (latest_bill.bill_date - first_bill.bill_date).days
    latest_lines = _latest_tyre_purchases(tyre_bills, lines_by_bill)

    return {
        "customer": {
            "id": customer.id,
            "name": customer.name,
            "segment": customer.segment,
            "source_customer_id": customer.source_customer_id,
        },
        "purchase_summary": {
            "bill_count": len(bills),
            "tyre_bill_count": len(tyre_bills),
            "service_only_bill_count": sum(1 for bill in bills if bill.service_only),
            "first_bill_date": _iso(first_bill.bill_date) if first_bill is not None else None,
            "latest_bill_date": _iso(latest_bill.bill_date) if latest_bill is not None else None,
            "tyre_quantity": sum(line.quantity for line in lines),
        },
        "purchase_frequency": {
            "bill_count": len(bills),
            "span_days": span_days,
        },
        "brand_preferences": _brand_preferences(lines),
        "tyre_sizes": _quantity_groups(lines, "size"),
        "patterns": _quantity_groups(lines, "pattern"),
        "repeat_purchases": _repeat_purchases(lines),
        "latest_tyre_purchase": latest_lines[0] if latest_lines else None,
        "latest_tyre_purchases": latest_lines,
        "vehicles": [_vehicle_fact(vehicle) for vehicle in sorted(vehicles, key=lambda row: row.id)],
        "service_history": _service_history(services),
    }


def customer_purchase_insights(
    db: Session,
    actor: User,
    customer_id: int,
    *,
    size: str | None = None,
    vehicle_no: str | None = None,
    today: date | None = None,
) -> dict:
    """Return profile facts plus deterministic insights and recommendations."""
    customer, bills, lines, services, vehicles = _load_customer_records(db, actor, customer_id)
    profile = customer_purchase_profile(db, actor, customer_id)
    bills_by_id = {bill.id: bill for bill in bills}
    chosen = _choose_size(size, vehicle_no, vehicles, bills, lines)
    history_bills, history_lines = _history_for_vehicle(vehicle_no, bills, lines)
    catalogue = _catalogue(db, actor)
    products, unavailable = _product_recommendations(chosen, history_bills, history_lines, catalogue)
    service_rows = _service_recommendations(
        db,
        actor,
        customer,
        bills,
        services,
        today or workshop_today(),
    )
    return {
        **profile,
        "size_choice": chosen,
        "insights": _insights(profile, bills_by_id, lines, chosen),
        "product_recommendations": products,
        "unavailable_preferred_products": unavailable,
        "service_recommendations": service_rows,
    }


def _load_customer_records(
    db: Session,
    actor: User,
    customer_id: int,
) -> tuple[Customer, list[SalesBill], list[SalesBillLine], list[SalesBillService], list[Vehicle]]:
    customer = (
        db.query(Customer)
        .filter(Customer.id == customer_id, Customer.dealer_setup_id == actor.dealer_setup_id)
        .one_or_none()
    )
    if customer is None:
        raise AuthFailure(404, "Customer not found.")
    vehicles = db.query(Vehicle).filter(Vehicle.customer_id == customer.id).order_by(Vehicle.id).all()
    bills = (
        db.query(SalesBill)
        .filter(
            SalesBill.dealer_setup_id == actor.dealer_setup_id,
            SalesBill.customer_id == customer.id,
        )
        .order_by(SalesBill.bill_date.desc(), SalesBill.id.desc())
        .all()
    )
    bills = sorted(bills, key=lambda bill: (bill.bill_date, bill.id), reverse=True)
    bill_ids = [bill.id for bill in bills]
    lines: list[SalesBillLine] = []
    services: list[SalesBillService] = []
    if bill_ids:
        lines = db.query(SalesBillLine).filter(SalesBillLine.bill_id.in_(bill_ids)).order_by(SalesBillLine.id).all()
        services = (
            db.query(SalesBillService)
            .filter(SalesBillService.bill_id.in_(bill_ids))
            .order_by(SalesBillService.id)
            .all()
        )
    return customer, bills, lines, services, vehicles


def _iso(value: date) -> str:
    return value.isoformat()


def _blank_to_none(value: str | None) -> str | None:
    if value is None or value.strip() == "":
        return None
    return value


def _vehicle_fact(vehicle: Vehicle) -> dict:
    return {
        "vehicle_no": vehicle.vehicle_no,
        "model": _blank_to_none(vehicle.model),
        "size": _blank_to_none(vehicle.size),
        "odometer": vehicle.odometer,
    }


def _brand_preferences(lines: list[SalesBillLine]) -> list[dict]:
    grouped: dict[tuple[str, str], dict[str, object]] = {}
    for line in lines:
        key = (line.brand_code, line.brand_name)
        row = grouped.setdefault(
            key,
            {"brand_code": line.brand_code, "brand_name": line.brand_name, "quantity": 0, "bill_ids": set()},
        )
        row["quantity"] = int(row["quantity"]) + line.quantity
        bill_ids = row["bill_ids"]
        assert isinstance(bill_ids, set)
        bill_ids.add(line.bill_id)
    rows = [
        {
            "brand_code": row["brand_code"],
            "brand_name": row["brand_name"],
            "quantity": row["quantity"],
            "bill_count": len(row["bill_ids"]),
        }
        for row in grouped.values()
    ]
    rows.sort(key=lambda row: (-int(row["quantity"]), str(row["brand_name"]), str(row["brand_code"])))
    return rows


def _quantity_groups(lines: list[SalesBillLine], field: str) -> list[dict]:
    grouped: dict[str, int] = defaultdict(int)
    for line in lines:
        grouped[str(getattr(line, field))] += line.quantity
    rows = [{field: key, "quantity": quantity} for key, quantity in grouped.items()]
    rows.sort(key=lambda row: (-int(row["quantity"]), str(row[field])))
    return rows


def _repeat_purchases(lines: list[SalesBillLine]) -> list[dict]:
    grouped: dict[tuple[str, str, str, str], dict[str, object]] = {}
    for line in lines:
        key = (line.brand_code, line.brand_name, line.pattern, line.size)
        row = grouped.setdefault(
            key,
            {
                "brand_code": line.brand_code,
                "brand_name": line.brand_name,
                "pattern": line.pattern,
                "size": line.size,
                "quantity": 0,
                "bill_ids": set(),
            },
        )
        row["quantity"] = int(row["quantity"]) + line.quantity
        bill_ids = row["bill_ids"]
        assert isinstance(bill_ids, set)
        bill_ids.add(line.bill_id)
    rows = []
    for row in grouped.values():
        bill_ids = row["bill_ids"]
        assert isinstance(bill_ids, set)
        if len(bill_ids) < 2:
            continue
        rows.append(
            {
                "brand_code": row["brand_code"],
                "brand_name": row["brand_name"],
                "pattern": row["pattern"],
                "size": row["size"],
                "quantity": row["quantity"],
                "bill_count": len(bill_ids),
            }
        )
    rows.sort(
        key=lambda row: (
            -int(row["quantity"]),
            str(row["brand_name"]),
            str(row["pattern"]),
            str(row["size"]),
        )
    )
    return rows


def _line_fact(bill: SalesBill, line: SalesBillLine) -> dict:
    return {
        "invoice_number": bill.number,
        "bill_date": _iso(bill.bill_date),
        "line_id": line.id,
        "product_id": line.product_id,
        "brand_code": line.brand_code,
        "brand_name": line.brand_name,
        "pattern": line.pattern,
        "size": line.size,
        "quantity": line.quantity,
    }


def _latest_tyre_purchases(
    tyre_bills: list[SalesBill],
    lines_by_bill: dict[int, list[SalesBillLine]],
) -> list[dict]:
    if not tyre_bills:
        return []
    bill = tyre_bills[0]
    lines = sorted(lines_by_bill[bill.id], key=lambda line: (-line.quantity, line.id))
    return [_line_fact(bill, line) for line in lines]


def _service_history(services: list[SalesBillService]) -> list[dict]:
    grouped: dict[str, dict[str, object]] = {}
    for service in services:
        row = grouped.setdefault(
            service.name,
            {
                "name": service.name,
                "service_entries": 0,
                "free_service_entries": 0,
                "paid_service_entries": 0,
                "count_basis": "service_lines",
            },
        )
        row["service_entries"] = int(row["service_entries"]) + 1
        if service.free:
            row["free_service_entries"] = int(row["free_service_entries"]) + 1
        else:
            row["paid_service_entries"] = int(row["paid_service_entries"]) + 1
    rows = list(grouped.values())
    rows.sort(key=lambda row: str(row["name"]))
    return rows


def _evidence_for(lines: list[SalesBillLine], bills_by_id: dict[int, SalesBill]) -> list[dict]:
    seen: set[int] = set()
    evidence = []
    for line in sorted(lines, key=lambda row: (bills_by_id[row.bill_id].bill_date, row.bill_id, row.id), reverse=True):
        bill = bills_by_id[line.bill_id]
        if bill.id in seen:
            continue
        seen.add(bill.id)
        evidence.append({"invoice_number": bill.number, "bill_date": _iso(bill.bill_date)})
    return evidence


def _insights(
    profile: dict,
    bills_by_id: dict[int, SalesBill],
    lines: list[SalesBillLine],
    chosen: dict,
) -> list[dict]:
    insights: list[dict] = []
    brands = profile["brand_preferences"]
    if brands:
        top = brands[0]
        matching = [line for line in lines if line.brand_code == top["brand_code"] and line.brand_name == top["brand_name"]]
        label = top["brand_name"] or "no brand"
        if int(top["bill_count"]) < 2:
            text = f"Recorded purchase: {label} on {int(top['quantity'])} tyre(s)."
            kind = "recorded_purchase"
        else:
            text = f"Most purchased brand: {label}, {int(top['quantity'])} tyres across {int(top['bill_count'])} bills."
            kind = "repeat_pattern"
        insights.append(
            {
                "id": "most-purchased-brand",
                "kind": kind,
                "text": text,
                "evidence": _evidence_for(matching, bills_by_id),
            }
        )
    sizes = profile["tyre_sizes"]
    if sizes:
        top = sizes[0]
        matching = [line for line in lines if line.size == top["size"]]
        bills = {line.bill_id for line in matching}
        label = top["size"] or "no size"
        if len(bills) < 2:
            text = f"Recorded purchase: size {label}."
            kind = "recorded_purchase"
        else:
            text = f"Most purchased tyre size: {label}, {int(top['quantity'])} tyres across {len(bills)} bills."
            kind = "repeat_pattern"
        insights.append({"id": "most-purchased-size", "kind": kind, "text": text, "evidence": _evidence_for(matching, bills_by_id)})
    patterns = profile["patterns"]
    if patterns:
        top = patterns[0]
        matching = [line for line in lines if line.pattern == top["pattern"]]
        bills = {line.bill_id for line in matching}
        label = top["pattern"] or "no pattern"
        if len(bills) < 2:
            text = f"Recorded purchase: pattern {label}."
            kind = "recorded_purchase"
        else:
            text = f"Most purchased pattern: {label}, {int(top['quantity'])} tyres across {len(bills)} bills."
            kind = "repeat_pattern"
        insights.append(
            {"id": "most-purchased-pattern", "kind": kind, "text": text, "evidence": _evidence_for(matching, bills_by_id)}
        )
    for index, repeat in enumerate(profile["repeat_purchases"]):
        matching = [
            line
            for line in lines
            if line.brand_code == repeat["brand_code"]
            and line.brand_name == repeat["brand_name"]
            and line.pattern == repeat["pattern"]
            and line.size == repeat["size"]
        ]
        insights.append(
            {
                "id": f"repeat-purchase-{index + 1}",
                "kind": "repeat_pattern",
                "text": (
                    f"Repeat purchase: {repeat['brand_name'] or 'no brand'} {repeat['pattern'] or 'no pattern'} "
                    f"{repeat['size'] or 'no size'} on {int(repeat['bill_count'])} bills."
                ),
                "evidence": _evidence_for(matching, bills_by_id),
            }
        )
    latest = profile["latest_tyre_purchases"]
    if latest:
        labels = ", ".join(
            f"{row['brand_name'] or 'no brand'} {row['pattern'] or 'no pattern'} {row['size'] or 'no size'} × {row['quantity']}"
            for row in latest
        )
        insights.append(
            {
                "id": "most-recent-tyre-purchase",
                "kind": "recorded_purchase",
                "text": f"Most recent tyre purchase on {latest[0]['invoice_number']}: {labels}.",
                "evidence": [{"invoice_number": latest[0]["invoice_number"], "bill_date": latest[0]["bill_date"]}],
            }
        )
    if len(profile["vehicles"]) > 1:
        text = f"Recorded history includes {len(profile['vehicles'])} vehicles."
        if chosen.get("size") is None:
            text += " Select a vehicle or size before a historical tyre size is used."
        elif chosen.get("source") == "shared_historical_size":
            text += f" Those records share one tyre size, {chosen['size']}."
        insights.append(
            {
                "id": "multiple-vehicles",
                "kind": "recorded_purchase",
                "text": text,
                "evidence": [],
            }
        )
    if len(profile["tyre_sizes"]) > 1:
        insights.append(
            {
                "id": "multiple-tyre-sizes",
                "kind": "recorded_purchase",
                "text": "Recorded purchases include more than one tyre size.",
                "evidence": _evidence_for(lines, bills_by_id),
            }
        )
    return insights


def _choose_size(
    size: str | None,
    vehicle_no: str | None,
    vehicles: list[Vehicle],
    bills: list[SalesBill],
    lines: list[SalesBillLine],
) -> dict:
    selected = (size or "").strip()
    if selected:
        return {
            "size": selected,
            "source": "selected_size",
            "reason": "Size selected on the current bill takes priority over historical sizes.",
        }
    lines_by_bill: dict[int, list[SalesBillLine]] = defaultdict(list)
    for line in lines:
        lines_by_bill[line.bill_id].append(line)
    selected_vehicle = (vehicle_no or "").strip()
    if selected_vehicle:
        key = _reg_key(selected_vehicle)
        vehicle = next((row for row in vehicles if _vehicle_key(row) == key), None)
        if vehicle is None:
            raise AuthFailure(404, "Vehicle not found.")
        vehicle_bills = [
            bill
            for bill in bills
            if _reg_key(bill.vehicle_no or "") == key and lines_by_bill.get(bill.id)
        ]
        if vehicle_bills:
            bill = vehicle_bills[0]
            chosen_line = sorted(lines_by_bill[bill.id], key=lambda line: (-line.quantity, line.id))[0]
            return {
                "size": chosen_line.size or None,
                "source": "selected_vehicle_history",
                "reason": (
                    f"No size was selected, so the latest tyre size on {vehicle.vehicle_no} "
                    f"bill {bill.number} was used."
                ),
            }
        recorded = _blank_to_none(vehicle.size)
        if recorded:
            return {
                "size": recorded,
                "source": "selected_vehicle_record",
                "reason": (
                    f"No size was selected, and {vehicle.vehicle_no} has no tyre bill, "
                    "so the recorded vehicle size was used."
                ),
            }
        return {
            "size": None,
            "source": "none",
            "reason": f"{vehicle.vehicle_no} has no recorded tyre size and no tyre bill.",
        }
    usable = _usable_sizes(vehicles, bills, lines_by_bill)
    if len(usable) > 1:
        return {
            "size": None,
            "source": "none",
            "reason": (
                "No size or vehicle was selected, and the recorded vehicles or purchases use more than one tyre size. "
                "Select a vehicle or size."
            ),
        }
    if len(usable) == 1:
        shared = next(iter(usable))
        return {
            "size": shared,
            "source": "shared_historical_size",
            "reason": (
                f"No size or vehicle was selected. The recorded history uses only {shared}, so that size was used."
            ),
        }
    return {
        "size": None,
        "source": "none",
        "reason": "No tyre size was selected and this customer has no usable historical tyre size.",
    }


def _vehicle_key(vehicle: Vehicle) -> str:
    return vehicle.reg_key or _reg_key(vehicle.vehicle_no)


def _usable_sizes(
    vehicles: list[Vehicle],
    bills: list[SalesBill],
    lines_by_bill: dict[int, list[SalesBillLine]],
) -> set[str]:
    usable: set[str] = set()
    for vehicle in vehicles:
        recorded = _blank_to_none(vehicle.size)
        if recorded:
            usable.add(recorded)
    bill_ids = {bill.id for bill in bills}
    for bill_id, bill_lines in lines_by_bill.items():
        if bill_id not in bill_ids:
            continue
        for line in bill_lines:
            size = _blank_to_none(line.size)
            if size:
                usable.add(size)
    return usable


def _history_for_vehicle(
    vehicle_no: str | None,
    bills: list[SalesBill],
    lines: list[SalesBillLine],
) -> tuple[list[SalesBill], list[SalesBillLine]]:
    selected = (vehicle_no or "").strip()
    if not selected:
        return bills, lines
    key = _reg_key(selected)
    kept = [bill for bill in bills if _reg_key(bill.vehicle_no or "") == key]
    bill_ids = {bill.id for bill in kept}
    return kept, [line for line in lines if line.bill_id in bill_ids]


def _catalogue(db: Session, actor: User) -> list[dict]:
    workshop_id = actor.dealer_setup_id
    brands = {row.id: row for row in db.query(CatalogueBrand).filter(CatalogueBrand.dealer_setup_id == workshop_id).all()}
    sizes = {row.id: row for row in db.query(TyreSize).filter(TyreSize.dealer_setup_id == workshop_id).all()}
    stock = _visible_stock(db, actor)
    see_cost = bool(capabilities_for(actor.role)["see_cost"])
    rows = []
    for product in db.query(Product).filter(Product.dealer_setup_id == workshop_id).order_by(Product.id).all():
        brand = brands.get(product.brand_id)
        size = sizes.get(product.size_id)
        if brand is None or size is None:
            continue
        item = {
            "product_id": product.id,
            "brand_code": brand.code,
            "brand_name": brand.name,
            "pattern": product.pattern,
            "size": size.label,
            "selling": _price_or_none(product.selling_price),
            "stock": int(stock.get(product.id, 0)),
            "is_active": bool(product.is_active),
        }
        if see_cost:
            item["invoice"] = _price_or_none(product.invoice_price)
        rows.append(item)
    return rows


def _product_recommendations(
    chosen: dict,
    bills: list[SalesBill],
    lines: list[SalesBillLine],
    catalogue: list[dict],
) -> tuple[list[dict], list[dict]]:
    size = chosen.get("size")
    if not size:
        return [], []
    bills_by_id = {bill.id: bill for bill in bills}
    history = [line for line in lines if line.size == size]
    purchased_ids = {line.product_id for line in history}
    purchased_brands = {line.brand_code for line in history if line.brand_code}
    purchased_patterns = {line.pattern for line in history if line.pattern}
    available: list[dict] = []
    unavailable: list[dict] = []
    for product in catalogue:
        if product["size"] != size:
            continue
        evidence = _evidence_for([line for line in history if line.product_id == product["product_id"]], bills_by_id)
        preferred = product["product_id"] in purchased_ids
        if not product["is_active"] or product["stock"] < 1 or product["selling"] is None:
            if preferred:
                reason = "Inactive product." if not product["is_active"] else "Out of stock."
                if product["selling"] is None:
                    reason = "Selling price is not set."
                unavailable.append(
                    {
                        "product_id": product["product_id"],
                        "brand_code": product["brand_code"],
                        "brand_name": product["brand_name"],
                        "pattern": product["pattern"],
                        "size": product["size"],
                        "selling": product["selling"],
                        "stock": product["stock"],
                        "available": False,
                        "reason": reason,
                        "evidence": evidence,
                    }
                )
            continue
        if preferred:
            basis = "previous_product"
            reason = "Previously purchased exact product, matching the chosen size, active and in stock."
        elif product["brand_code"] in purchased_brands or product["pattern"] in purchased_patterns:
            basis = "previous_brand_or_pattern"
            reason = "Same size and a previously purchased brand or pattern, active and in stock."
            evidence = _evidence_for(
                [line for line in history if line.brand_code == product["brand_code"] or line.pattern == product["pattern"]],
                bills_by_id,
            )
        else:
            basis = "catalogue_match"
            reason = f"Catalogue match for size {size}. This product is active and in stock."
            evidence = []
        available.append(
            {
                "product_id": product["product_id"],
                "brand_code": product["brand_code"],
                "brand_name": product["brand_name"],
                "pattern": product["pattern"],
                "size": product["size"],
                "selling": product["selling"],
                "stock": product["stock"],
                "basis": basis,
                "reason": reason,
                "evidence": evidence,
                "facts": {"selling": product["selling"], "stock": product["stock"], "size_source": chosen["source"]},
            }
        )
    rank = {"previous_product": 0, "previous_brand_or_pattern": 1, "catalogue_match": 2}
    available.sort(key=lambda row: (rank[str(row["basis"])], -int(row["stock"]), str(row["brand_name"]), str(row["pattern"])))
    unavailable.sort(key=lambda row: int(row["product_id"]))
    return available, unavailable


def _priced_services(db: Session, actor: User) -> set[str]:
    return {
        row.name
        for row in db.query(ServicePrice).filter(ServicePrice.dealer_setup_id == actor.dealer_setup_id).all()
        if row.name in _BILL_SERVICES
    }


def _service_recommendations(
    db: Session,
    actor: User,
    customer: Customer,
    bills: list[SalesBill],
    services: list[SalesBillService],
    today: date,
) -> list[dict]:
    priced = _priced_services(db, actor)
    rule = (
        db.query(FreeServiceRule)
        .filter(FreeServiceRule.dealer_setup_id == actor.dealer_setup_id)
        .one_or_none()
    )
    rows: list[dict] = []
    recommended: set[str] = set()
    history_names = {service.name for service in services}
    if rule is not None:
        source = next((bill for bill in bills if bill.tyre_count >= rule.min_tyres), None)
        for name in rule.services:
            if name not in _BILL_SERVICES or name not in priced or name in recommended:
                continue
            if _follow_up_free(db, customer.id, name, rule, today):
                evidence = []
                if source is not None:
                    evidence = [
                        {
                            "invoice_number": source.number,
                            "bill_date": _iso(source.bill_date),
                            "supports": "follow_up_source_tyre_bill",
                        }
                    ]
                rows.append(
                    {
                        "name": name,
                        "charge": "conditional",
                        "category": "follow_up_eligible",
                        "basis": "free_service_rule",
                        "reason": (
                            f"{name} may qualify for follow-up eligibility. The source tyre invoice is the latest bill "
                            f"with at least {rule.min_tyres} tyres, and it is within {rule.follow_up_days} days. "
                            "That source invoice does not by itself prove the follow-up service is unused. "
                            "The separate minimum-tyre rule can make this service free on a bill that contains at least "
                            f"{rule.min_tyres} tyres. The final charge is determined by the actual bill. "
                            "An explicit paid-service choice is kept, and this recommendation does not override it."
                        ),
                        "evidence": evidence,
                        "facts": {
                            "follow_up_eligible": True,
                            "follow_up_days": rule.follow_up_days,
                            "min_tyres": rule.min_tyres,
                            "minimum_tyre_rule": "separate",
                            "source_invoice_proves_unused": False,
                            "explicit_paid_choice_preserved": True,
                            "final_charge": "determined_by_billing",
                        },
                    }
                )
                recommended.add(name)
            elif name in history_names:
                last = _last_service_bill(name, bills, services)
                rows.append(
                    {
                        "name": name,
                        "charge": "recorded",
                        "category": "historical",
                        "basis": "purchase_history",
                        "reason": (
                            f"{name} appears in saved service entries. A historical free or paid entry does not make a "
                            f"future {name} free. The final charge is determined by the actual bill."
                        ),
                        "evidence": last,
                        "facts": {"free_now": False, "final_charge": "determined_by_billing"},
                    }
                )
                recommended.add(name)
    if "Nitrogen" in priced and "Nitrogen" not in recommended:
        rows.append(
            {
                "name": "Nitrogen",
                "charge": "conditional",
                "category": "billing_determined",
                "basis": "bridgestone_rule",
                "reason": (
                    "Nitrogen is free only if the actual bill includes a tyre whose current catalogue brand code is BS. "
                    "A recommended Bridgestone product does not make Nitrogen free. Billing determines the final charge."
                ),
                "evidence": [],
                "facts": {
                    "requires_brand_code_on_bill": "BS",
                    "final_charge": "determined_by_billing",
                },
            }
        )
    return rows


def _last_service_bill(name: str, bills: list[SalesBill], services: list[SalesBillService]) -> list[dict]:
    bills_by_id = {bill.id: bill for bill in bills}
    matching = [service for service in services if service.name == name and service.bill_id in bills_by_id]
    if not matching:
        return []
    bill = max((bills_by_id[service.bill_id] for service in matching), key=lambda row: (row.bill_date, row.id))
    return [{"invoice_number": bill.number, "bill_date": _iso(bill.bill_date)}]
