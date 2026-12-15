from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator

HorizonMonths = Literal[1, 3, 6, 12]
SeasonSource = Literal["flat", "supplied"]


class ForecastRequest(BaseModel):
    tyres_sold: float = Field(ge=0)
    tyres_bought: float = Field(ge=0)
    vehicles_serviced: float = Field(ge=0)
    stock_quantity: float = Field(ge=0)
    selling_price: float = Field(ge=0)
    purchase_cost: float = Field(ge=0)
    margin_percent: float = Field(ge=-20, le=60)
    service_charge: float = Field(ge=0)
    tyres_sold_swing: float = Field(ge=0, le=40)
    tyres_bought_swing: float = Field(ge=0, le=40)
    vehicles_serviced_swing: float = Field(ge=0, le=40)
    stock_quantity_swing: float = Field(ge=0, le=40)
    selling_price_swing: float = Field(ge=0, le=40)
    purchase_cost_swing: float = Field(ge=0, le=40)
    margin_swing: float = Field(ge=0, le=5)
    cash_in_hand: float = Field(ge=0)
    bank_balance: float = Field(ge=0)
    fixed_expenses: float = Field(ge=0)
    customer_balance: float = Field(ge=0)
    credit_outstanding: float = Field(ge=0)
    supplier_balance: float = Field(ge=0)
    supplier_days: int = Field(ge=0, le=90)
    holding_cost_percent: float = Field(ge=0, le=30)
    horizon_months: HorizonMonths
    as_of: date | None = None
    season: list[float] | None = None

    @field_validator("margin_swing")
    @classmethod
    def margin_swing_uses_half_point_steps(cls, value: float) -> float:
        steps = value * 2
        if abs(steps - round(steps)) > 1e-9:
            raise ValueError("Margin swing uses steps of 0.5.")
        return value

    @field_validator("season")
    @classmethod
    def season_is_twelve_positive_indexes(cls, value: list[float] | None) -> list[float] | None:
        if value is None:
            return None
        if len(value) != 12:
            raise ValueError("Season needs twelve indexes.")
        if any(index <= 0 for index in value):
            raise ValueError("Season indexes must be positive.")
        return value


class Band(BaseModel):
    low: float
    likely: float
    high: float


class ForecastMonth(BaseModel):
    name: str
    sales: Band
    profit: Band
    money_in: Band
    paid_to_suppliers: Band
    fixed_expenses: float
    closing_cash: Band


class ForecastTotals(BaseModel):
    sales: float
    profit: float
    money_in: float
    paid_to_suppliers: float
    fixed_expenses: float


class ForecastResponse(BaseModel):
    sales: Band
    profit: Band
    lowest_cash: Band
    shortfall_probability: float
    season_source: SeasonSource
    months: list[ForecastMonth]
    totals: ForecastTotals
