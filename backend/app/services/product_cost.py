"""Landing cost for one product. This is the HTML cost() formula.

A purchase lot stores landing_cost().bill for the line rate and that line's trade percent.
"""

from __future__ import annotations

import re
from datetime import date

_RIM = re.compile(r"R(\d+)")
_SPEED = "QRSTHVW"


def rim_of(size: str) -> int | None:
    match = _RIM.search(size or "")
    if match is None:
        return None
    return int(match.group(1))


def below_rating(load_index: int, speed_rating: str, required_load: int, required_speed: str) -> bool:
    speed = _SPEED.find(speed_rating)
    required = _SPEED.find(required_speed)
    if speed < 0 or required < 0:
        return load_index < required_load
    return load_index < required_load or speed < required


def applies(discount: dict, *, product_id: int, size: str, today: date) -> bool:
    starts = discount.get("starts_on")
    ends = discount.get("ends_on")
    if starts is not None and today < starts:
        return False
    if ends is not None and today > ends:
        return False
    target = discount.get("applies_to") or "All SKUs"
    if target.startswith("sku:"):
        return target[4:] == str(product_id)
    if target == "All SKUs":
        return True
    rim = rim_of(size)
    if target == '16" and above':
        return rim is not None and rim >= 16
    if target == '15" and above':
        return rim is not None and rim >= 15
    if target == '14" and below':
        return rim is not None and rim <= 14
    return True


def landing_cost(
    *,
    product_id: int,
    size: str,
    invoice: float,
    selling: float,
    incentive: float,
    incentive_on_bill: bool,
    discounts: list[dict],
    today: date,
) -> dict:
    """Match the reference cost() and costParts() results for one product."""
    on_percent = 0.0
    on_rupees = 0.0
    after_percent = 0.0
    after_rupees = 0.0
    free_goods = 1.0
    on_parts: list[tuple[str, float]] = []
    off_parts: list[tuple[str, float]] = []
    free_row: dict | None = None
    for discount in discounts:
        value = float(discount.get("value") or 0)
        if not value or not applies(discount, product_id=product_id, size=size, today=today):
            continue
        if discount.get("kind") == "fg":
            free_row = discount
            received = int(discount.get("get_count") or 1)
            if discount.get("mode") == "on":
                free_goods = value / (value + received)
            else:
                after_percent += (100 * received) / (value + received)
            continue
        if discount.get("unit") == "%":
            if discount.get("mode") == "on":
                on_percent += value
                on_parts.append((f"{discount['name']} {value:g}%", invoice * value / 100))
            else:
                after_percent += value
                off_parts.append((f"{discount['name']} {value:g}%", invoice * value / 100))
        elif discount.get("mode") == "on":
            on_rupees += value
            on_parts.append((str(discount["name"]), value))
        else:
            after_rupees += value
            off_parts.append((str(discount["name"]), value))
    if free_row is not None:
        received = int(free_row.get("get_count") or 1)
        bought = float(free_row["value"])
        label = f"Free goods (buy {bought:g} get {received})"
        if free_row.get("mode") == "on":
            on_parts.append((label, invoice * (1 - on_percent / 100) * (received / (bought + received))))
        else:
            off_parts.append((label, (invoice * received) / (bought + received)))
    if incentive:
        label = "SKU incentive"
        if incentive_on_bill:
            on_rupees += incentive
            on_parts.append((label, incentive))
        else:
            after_rupees += incentive
            off_parts.append((label, incentive))
    bill = invoice * (1 - on_percent / 100) * free_goods - on_rupees
    after = invoice * (after_percent / 100) + after_rupees
    true_nlc = bill - after
    margin_today = selling - bill
    true_margin = selling - true_nlc
    return {
        "bill": bill,
        "after": after,
        "true_nlc": true_nlc,
        "on_amount": invoice - bill,
        "off_amount": bill - true_nlc,
        "margin_today": margin_today,
        "true_margin": true_margin,
        "margin_today_pct": (margin_today / selling) if selling else 0.0,
        "true_margin_pct": (true_margin / selling) if selling else 0.0,
        "discount_pct": ((invoice - true_nlc) / invoice) if invoice else 0.0,
        "on_parts": [{"label": label, "amount": amount} for label, amount in on_parts],
        "off_parts": [{"label": label, "amount": amount} for label, amount in off_parts],
    }
