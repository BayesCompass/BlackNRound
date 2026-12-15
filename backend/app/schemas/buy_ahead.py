"""Request and response contract for the buy-ahead calculation.

The field descriptions are the Task 4 contract. Quantity, saving, holding
cost, and credit use the unrounded expected stock. The two week figures are
display values and are not substituted back into those calculations.
"""

from datetime import date

from pydantic import BaseModel, Field, field_validator, model_validator

from app.utils.dates import workshop_today

_NO_ORDER_MESSAGE = (
    "a scenario can be entered, and a reliable order quantity cannot be "
    "calculated until stock and the last 90 days of sales are available."
)


class BuyAheadSizeRequest(BaseModel):
    """One size the dealer typed. Nothing is loaded from a catalogue."""

    size: str = Field(description="Tyre size label. Trimmed, 1 to 40 characters.")
    pattern: str = Field(description="Pattern name. Trimmed, may be empty, at most 40 characters.")
    sold_90: int = Field(ge=0, description="Tyres of this size sold in the last 90 days. Below 3 is excluded.")
    stock: float = Field(ge=0, allow_inf_nan=False, description="Tyres in stock now.")
    purchase_cost: float = Field(
        ge=0,
        allow_inf_nan=False,
        description="Ex-GST purchase cost for one tyre.",
    )

    @field_validator("size")
    @classmethod
    def size_is_present(cls, value: str) -> str:
        trimmed = value.strip()
        if not 1 <= len(trimmed) <= 40:
            raise ValueError("Size must be 1 to 40 characters.")
        return trimmed

    @field_validator("pattern")
    @classmethod
    def pattern_is_trimmed(cls, value: str) -> str:
        trimmed = value.strip()
        if len(trimmed) > 40:
            raise ValueError("Pattern must be at most 40 characters.")
        return trimmed


class BuyAheadRequest(BaseModel):
    """Every money figure is supplied here. The endpoint does not read the books."""

    brand: str = Field(description="Brand the dealer typed. Trimmed, 1 to 80 characters. No catalogue lookup.")
    price_change_percent: float = Field(
        allow_inf_nan=False,
        description="Price change in percent. Positive is a rise. Zero or negative is a fall.",
    )
    effective_on: date = Field(description="Workshop date the price change starts. Must be after the anchor date.")
    holding_cost_percent: float = Field(
        ge=0.5,
        allow_inf_nan=False,
        description="Holding cost for one month, in percent. Minimum 0.5. No maximum.",
    )
    cash_in_hand: float = Field(ge=0, allow_inf_nan=False, description="Cash in hand today, in rupees.")
    bank_balance: float = Field(ge=0, allow_inf_nan=False, description="Bank balance today, in rupees.")
    weeks: int | None = Field(
        default=None,
        ge=0,
        le=13,
        description="Week to calculate. Omitted or null uses the recommended week. 0 buys nothing.",
    )
    as_of: date | None = Field(
        default=None,
        description="Anchor workshop date. Omitted means the current workshop date in Asia/Kolkata.",
    )
    sizes: list[BuyAheadSizeRequest] | None = Field(
        default=None,
        description="Size rows. Omitted, null, or empty accepts the scenario and calculates no order.",
    )

    @field_validator("brand")
    @classmethod
    def brand_is_present(cls, value: str) -> str:
        trimmed = value.strip()
        if not 1 <= len(trimmed) <= 80:
            raise ValueError("Brand must be 1 to 80 characters.")
        return trimmed

    @model_validator(mode="after")
    def effective_date_is_after_the_anchor(self) -> "BuyAheadRequest":
        anchor = self.as_of if self.as_of is not None else workshop_today()
        if self.effective_on <= anchor:
            raise ValueError("The price change must be after the anchor date.")
        return self


class BuyAheadSizeResult(BaseModel):
    """One kept size for the week whose figures are returned."""

    size: str = Field(description="Trimmed size label from the request.")
    pattern: str = Field(description="Trimmed pattern from the request. May be empty.")
    monthly_pace: float = Field(description="Unrounded monthly selling pace, sold_90 / 3.")
    expected_stock: float = Field(
        description=(
            "Unrounded stock expected on the change date. Quantity, saving, holding cost, "
            "and credit use this value. A rounded copy must not be substituted back into those calculations."
        )
    )
    quantity: int = Field(description="Extra tyres to buy for this size in the returned week. Zero on a fall.")
    saving: float = Field(description="Ex-GST price saving for this size in the returned week.")
    holding_cost: float = Field(description="Ex-GST holding cost for this size in the returned week.")
    credit: float = Field(
        description="This size's ex-GST price-drop credit before the ₹500 test. Zero on a rise."
    )
    weeks_stock_now: int = Field(
        description=(
            "Display only. JavaScript Math.round of stock / monthly pace × 4.333. "
            "Returned for a price rise and a price fall. Not used in the money calculation."
        )
    )
    weeks_covered_after: int = Field(
        description=(
            "Display only. JavaScript Math.round of (Math.round(expected stock) + quantity) / "
            "monthly pace × 4.333. The rounded expected stock is used only here. "
            "On a price fall the quantity is 0, so this is the weeks of cover of the rounded "
            "expected stock. The value is returned for a fall; the screen shows the column for a rise."
        )
    )


class BuyAheadResponse(BaseModel):
    """Calculated fields are omitted when no size qualifies. A calculated zero is present."""

    order_possible: bool = Field(
        description="True only when the returned week's total quantity is greater than zero."
    )
    excluded_count: int = Field(
        description="Submitted rows with sold_90 below 3. Zero when no rows were submitted."
    )
    brand: str = Field(description="Trimmed brand accepted on the request.")
    effective_on: date = Field(description="Accepted price-change date.")
    price_change_percent: float = Field(description="Accepted price change in percent. Positive is a rise.")
    sizes: list[BuyAheadSizeResult] = Field(
        description="Kept rows in request order. Empty when no row sold 3 or more."
    )
    message: str | None = Field(
        default=None,
        description=f"Present only when no size rows were submitted. The text is: {_NO_ORDER_MESSAGE}",
    )
    recommended_week: int | None = Field(
        default=None,
        description=(
            "Week 0 to 13 selected by the cash-floor rule. Week 0 is the fallback and buys nothing. "
            "Present only when at least one size is kept."
        ),
    )
    week: int | None = Field(
        default=None,
        description="The week the figures describe: the requested week, or the recommended week when none was sent.",
    )
    quantity: int | None = Field(default=None, description="Total extra tyres for the returned week.")
    saving: float | None = Field(default=None, description="Total ex-GST price saving for the returned week.")
    holding_cost: float | None = Field(default=None, description="Total ex-GST holding cost for the returned week.")
    net_saving: float | None = Field(default=None, description="Saving minus holding cost for the returned week.")
    money_needed: float | None = Field(
        default=None,
        description="Total purchase cost for the returned week, including GST at 18 percent.",
    )
    cash_left: float | None = Field(
        default=None,
        description="Cash in hand plus bank balance minus money needed. Not raised to the ₹1,00,000 floor.",
    )
    credit: float | None = Field(
        default=None,
        description="Total ex-GST price-drop credit, including when it is below ₹500.",
    )
    credit_claimable: bool | None = Field(
        default=None,
        description="True when the total credit is at least ₹500. The threshold is not applied to each size.",
    )
    weekly_net_savings: list[float] | None = Field(
        default=None,
        description="Net saving for weeks 0 through 13. Every entry is 0 on a fall or a zero price change.",
    )
