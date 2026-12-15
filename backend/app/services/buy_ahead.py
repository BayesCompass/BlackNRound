"""Price-change buy-ahead calculation.

The arithmetic follows baCalc and baBest in the HTML reference and the rules
in docs/simulation-functional-specification.md. It does not read or write the
database, a catalogue, or the month-by-month forecast.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from app.schemas.buy_ahead import (
    BuyAheadRequest,
    BuyAheadResponse,
    BuyAheadSizeRequest,
    BuyAheadSizeResult,
)
from app.utils.dates import workshop_today

_WEEKS_PER_MONTH = 4.333
_CASH_FLOOR = 100_000.0
_CLAIM_MINIMUM = 500.0
_WEEK_COUNT = 14
_NO_ORDER_MESSAGE = (
    "a scenario can be entered, and a reliable order quantity cannot be "
    "calculated until stock and the last 90 days of sales are available."
)


def _js_round(value: float) -> int:
    """JavaScript Math.round. A positive half rounds upward."""
    return math.floor(value + 0.5)


@dataclass(frozen=True)
class _Kept:
    size: str
    pattern: str
    pace: float
    stock: float
    purchase_cost: float
    expected: float


@dataclass(frozen=True)
class _SizeWeek:
    quantity: int
    saving: float
    holding_cost: float
    credit: float


@dataclass(frozen=True)
class _Week:
    rows: list[_SizeWeek]
    quantity: int
    saving: float
    holding_cost: float
    net: float
    money_needed: float
    cash_left: float
    credit: float


def _kept_rows(sizes: list[BuyAheadSizeRequest], days: int) -> tuple[list[_Kept], int]:
    kept: list[_Kept] = []
    excluded = 0
    for row in sizes:
        if row.sold_90 < 3:
            excluded += 1
            continue
        pace = row.sold_90 / 3
        expected = max(0.0, row.stock - pace * days / 30)
        kept.append(
            _Kept(
                size=row.size,
                pattern=row.pattern,
                pace=pace,
                stock=row.stock,
                purchase_cost=row.purchase_cost,
                expected=expected,
            )
        )
    return kept, excluded


def _size_week(item: _Kept, week: int, rise: float, monthly_holding: float) -> _SizeWeek:
    if rise > 0:
        raw = min(item.pace * week / _WEEKS_PER_MONTH, item.pace * 3) - item.expected
        quantity = max(0, _js_round(raw))
        saving = quantity * item.purchase_cost * rise
        holding_cost = quantity * item.purchase_cost * monthly_holding * (quantity / item.pace) / 2
        return _SizeWeek(quantity=quantity, saving=saving, holding_cost=holding_cost, credit=0.0)
    credit = item.expected * item.purchase_cost * abs(rise)
    return _SizeWeek(quantity=0, saving=0.0, holding_cost=0.0, credit=credit)


def _evaluate(kept: list[_Kept], week: int, rise: float, monthly_holding: float, opening_cash: float) -> _Week:
    rows = [_size_week(item, week, rise, monthly_holding) for item in kept]
    saving = sum(row.saving for row in rows)
    holding_cost = sum(row.holding_cost for row in rows)
    credit = sum(row.credit for row in rows)
    money_needed = sum(row.quantity * item.purchase_cost * 1.18 for row, item in zip(rows, kept, strict=True))
    return _Week(
        rows=rows,
        quantity=sum(row.quantity for row in rows),
        saving=saving,
        holding_cost=holding_cost,
        net=saving - holding_cost,
        money_needed=money_needed,
        cash_left=opening_cash - money_needed,
        credit=credit,
    )


def _recommend(weeks: list[_Week]) -> int:
    """Week 0 is the fallback. A later week must beat the baseline by more than ₹1 and leave the floor."""
    recommended = 0
    baseline = -1.0
    for index, result in enumerate(weeks):
        if result.net > baseline + 1 and result.cash_left >= _CASH_FLOOR:
            recommended = index
            baseline = result.net
    return recommended


def _size_result(item: _Kept, row: _SizeWeek) -> BuyAheadSizeResult:
    rounded_expected = _js_round(item.expected)
    return BuyAheadSizeResult(
        size=item.size,
        pattern=item.pattern,
        monthly_pace=item.pace,
        expected_stock=item.expected,
        quantity=row.quantity,
        saving=row.saving,
        holding_cost=row.holding_cost,
        credit=row.credit,
        weeks_stock_now=_js_round(item.stock / item.pace * _WEEKS_PER_MONTH),
        weeks_covered_after=_js_round((rounded_expected + row.quantity) / item.pace * _WEEKS_PER_MONTH),
    )


def _accepted(payload: BuyAheadRequest, *, message: str | None, excluded_count: int) -> BuyAheadResponse:
    return BuyAheadResponse(
        order_possible=False,
        excluded_count=excluded_count,
        brand=payload.brand,
        effective_on=payload.effective_on,
        price_change_percent=payload.price_change_percent,
        sizes=[],
        message=message,
    )


def run_buy_ahead(payload: BuyAheadRequest) -> BuyAheadResponse:
    submitted = payload.sizes or []
    if not submitted:
        return _accepted(payload, message=_NO_ORDER_MESSAGE, excluded_count=0)

    anchor = payload.as_of if payload.as_of is not None else workshop_today()
    kept, excluded_count = _kept_rows(submitted, (payload.effective_on - anchor).days)
    if not kept:
        return _accepted(payload, message=None, excluded_count=excluded_count)

    rise = payload.price_change_percent / 100
    monthly_holding = payload.holding_cost_percent / 100
    opening_cash = payload.cash_in_hand + payload.bank_balance
    weeks = [_evaluate(kept, week, rise, monthly_holding, opening_cash) for week in range(_WEEK_COUNT)]
    recommended = _recommend(weeks)
    selected = payload.weeks if payload.weeks is not None else recommended
    chosen = weeks[selected]
    return BuyAheadResponse(
        order_possible=chosen.quantity > 0,
        excluded_count=excluded_count,
        brand=payload.brand,
        effective_on=payload.effective_on,
        price_change_percent=payload.price_change_percent,
        sizes=[_size_result(item, row) for item, row in zip(kept, chosen.rows, strict=True)],
        recommended_week=recommended,
        week=selected,
        quantity=chosen.quantity,
        saving=chosen.saving,
        holding_cost=chosen.holding_cost,
        net_saving=chosen.net,
        money_needed=chosen.money_needed,
        cash_left=chosen.cash_left,
        credit=chosen.credit,
        credit_claimable=chosen.credit >= _CLAIM_MINIMUM,
        weekly_net_savings=[result.net for result in weeks],
    )
