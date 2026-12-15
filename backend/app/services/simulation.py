"""Month-by-month forecast.

The draw follows `rngSeed`, `normal`, and `simRun` in the HTML reference and
the rules in docs/simulation-functional-specification.md. It does not read
or write the database.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

from app.schemas.simulation import (
    Band,
    ForecastMonth,
    ForecastRequest,
    ForecastResponse,
    ForecastTotals,
)
from app.utils.dates import workshop_today

PATH_COUNT = 800
SEED = 20261116
_MODULUS = 4294967296
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


class _Generator:
    """32-bit LCG. The first call advances the seed, matching the HTML generator."""

    def __init__(self) -> None:
        self._state = SEED

    def uniform(self) -> float:
        self._state = (self._state * 1664525 + 1013904223) % _MODULUS
        return self._state / _MODULUS


def _normal(generator: _Generator) -> float:
    u = max(1e-9, generator.uniform())
    v = generator.uniform()
    return math.sqrt(-2.0 * math.log(u)) * math.cos(2.0 * math.pi * v)


def _level(generator: _Generator, swing: float) -> float:
    return 1 + (swing / 100) * _normal(generator)


def _wobble(generator: _Generator, swing: float) -> float:
    # A swing of zero still consumes a sample. Skipping it would move every later draw.
    return 1 + (swing / 300) * _normal(generator)


def _quantile(samples: list[float], probability: float) -> float:
    ordered = sorted(samples)
    index = (len(ordered) - 1) * probability
    lower = math.floor(index)
    upper = min(len(ordered) - 1, lower + 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (index - lower)


def _band(samples: list[float]) -> Band:
    return Band(
        low=_quantile(samples, 0.1),
        likely=_quantile(samples, 0.5),
        high=_quantile(samples, 0.9),
    )


def _month_name(anchor: date, offset: int) -> str:
    month_index = anchor.month - 1 + offset
    year = anchor.year + month_index // 12
    month = month_index % 12
    return f"{_MONTHS[month]} {year % 100:02d}"


@dataclass(frozen=True)
class ForecastDraw:
    response: ForecastResponse
    supplier_payments_by_month: tuple[tuple[float, ...], ...]


def run_forecast(request: ForecastRequest) -> ForecastDraw:
    if request.season is None:
        season = (1.0,) * 12
        season_source = "flat"
    else:
        season = tuple(request.season)
        season_source = "supplied"

    horizon = request.horizon_months
    delay = request.supplier_days / 30
    whole = math.floor(delay)
    fraction = delay - whole
    opening_months = min(horizon, max(1, math.ceil(delay)))
    opening_share = request.supplier_balance / opening_months
    anchor = request.as_of or workshop_today()
    generator = _Generator()

    sales_totals: list[float] = []
    profit_totals: list[float] = []
    lowest_cash: list[float] = []
    monthly_sales: list[list[float]] = [[] for _ in range(horizon)]
    monthly_profit: list[list[float]] = [[] for _ in range(horizon)]
    monthly_money_in: list[list[float]] = [[] for _ in range(horizon)]
    monthly_paid: list[list[float]] = [[] for _ in range(horizon)]
    monthly_cash: list[list[float]] = [[] for _ in range(horizon)]

    for _path in range(PATH_COUNT):
        # Path levels, in the HTML order. Purchase cost and stock are not wobbled again.
        level_tyres = _level(generator, request.tyres_sold_swing)
        level_price = _level(generator, request.selling_price_swing)
        level_margin = request.margin_swing * _normal(generator)
        level_vehicles = _level(generator, request.vehicles_serviced_swing)
        level_bought = _level(generator, request.tyres_bought_swing)
        level_cost = _level(generator, request.purchase_cost_swing)
        level_stock = _level(generator, request.stock_quantity_swing)

        stock_value = max(0.0, request.stock_quantity * level_stock) * max(
            0.0, request.purchase_cost * level_cost
        )
        holding_cost = stock_value * request.holding_cost_percent / 100 / 12
        payments = [opening_share if index < opening_months else 0.0 for index in range(horizon + 4)]
        cash = request.cash_in_hand + request.bank_balance
        low = math.inf
        sales_sum = 0.0
        profit_sum = 0.0

        for month in range(horizon):
            # Season applies to the three quantities the HTML seasons. Price does not.
            index = season[month % 12]
            tyres = max(
                0.0,
                request.tyres_sold * index * level_tyres * _wobble(generator, request.tyres_sold_swing),
            )
            price = max(
                0.0,
                request.selling_price * level_price * _wobble(generator, request.selling_price_swing),
            )
            margin = min(0.6, max(-0.2, (request.margin_percent + level_margin) / 100))
            vehicles = max(
                0.0,
                request.vehicles_serviced
                * index
                * level_vehicles
                * _wobble(generator, request.vehicles_serviced_swing),
            )
            purchase = max(
                0.0,
                request.tyres_bought * index * level_bought * _wobble(generator, request.tyres_bought_swing),
            ) * max(0.0, request.purchase_cost * level_cost)
            sales = tyres * price + vehicles * request.service_charge
            profit = (
                tyres * price * margin
                + vehicles * request.service_charge
                - request.fixed_expenses
                - holding_cost
            )
            money_in = sales
            if month == 0:
                money_in += request.customer_balance - request.credit_outstanding
            payments[month + whole] += purchase * (1 - fraction)
            payments[month + whole + 1] += purchase * fraction
            cash += money_in - payments[month] - request.fixed_expenses - holding_cost
            if cash < low:
                low = cash
            monthly_sales[month].append(sales)
            monthly_profit[month].append(profit)
            monthly_money_in[month].append(money_in)
            monthly_paid[month].append(payments[month])
            monthly_cash[month].append(cash)
            sales_sum += sales
            profit_sum += profit

        sales_totals.append(sales_sum)
        profit_totals.append(profit_sum)
        lowest_cash.append(low)

    sales_bands = [_band(samples) for samples in monthly_sales]
    profit_bands = [_band(samples) for samples in monthly_profit]
    money_bands = [_band(samples) for samples in monthly_money_in]
    paid_bands = [_band(samples) for samples in monthly_paid]
    cash_bands = [_band(samples) for samples in monthly_cash]
    months = [
        ForecastMonth(
            name=_month_name(anchor, month),
            sales=sales_bands[month],
            profit=profit_bands[month],
            money_in=money_bands[month],
            paid_to_suppliers=paid_bands[month],
            fixed_expenses=request.fixed_expenses,
            closing_cash=cash_bands[month],
        )
        for month in range(horizon)
    ]
    response = ForecastResponse(
        sales=_band(sales_totals),
        profit=_band(profit_totals),
        lowest_cash=_band(lowest_cash),
        shortfall_probability=sum(value < 0 for value in lowest_cash) / PATH_COUNT,
        season_source=season_source,
        months=months,
        totals=ForecastTotals(
            sales=sum(band.likely for band in sales_bands),
            profit=sum(band.likely for band in profit_bands),
            money_in=sum(band.likely for band in money_bands),
            paid_to_suppliers=sum(band.likely for band in paid_bands),
            fixed_expenses=request.fixed_expenses * horizon,
        ),
    )
    return ForecastDraw(
        response=response,
        supplier_payments_by_month=tuple(tuple(samples) for samples in monthly_paid),
    )
