from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SpeedRating = Literal["Q", "R", "S", "T", "H", "V", "W"]
DiscountMode = Literal["on", "after"]
SizeGroup = Literal["All SKUs", '16" and above', '15" and above', '14" and below']
BenefitKind = Literal["₹ per tyre", "% of value", "Gift only"]
TargetKind = Literal["Tyres", "Value (₹)"]


class CostPart(BaseModel):
    label: str
    amount: float


class ProductCost(BaseModel):
    bill: float
    after: float
    true_nlc: float
    on_amount: float
    off_amount: float
    margin_today: float
    true_margin: float
    margin_today_pct: float
    true_margin_pct: float
    discount_pct: float
    on_parts: list[CostPart]
    off_parts: list[CostPart]


class ProductItem(BaseModel):
    id: int
    brand_code: str
    brand_name: str
    color: str
    size: str
    pattern: str
    load_index: int
    speed_rating: str
    required_load: int
    required_speed: str
    below: bool
    gst_code: str
    gst_name: str
    hsn: str
    gst_rate: float
    selling: float | None
    mrp_incl: float | None
    rsp_incl: float | None = None
    selling_incl: float | None
    sku: str | None = None
    basic_dealer_price: float | None = None
    mrp: float | None = None
    extra_load: bool = False
    added_by_shop: bool
    unit_of_measure: str = "NOS"
    is_active: bool = True
    stock: int
    sold_90: int
    invoice: float | None = None
    rsp: float | None = None
    incentive: float | None = None
    incentive_on_bill: bool | None = None
    cost: ProductCost | None = None


class BrandItem(BaseModel):
    code: str
    name: str
    color: str
    tread: str
    warranty_years: int
    claimed_km: int
    line_name: str


class SizeItem(BaseModel):
    label: str
    required_load: int
    required_speed: str


class GstItem(BaseModel):
    code: str
    name: str
    hsn: str
    rate: float
    effective_from: str
    is_service: bool
    product_count: int


class GstHistoryItem(BaseModel):
    name: str
    hsn: str
    rate: float
    effective_from: str
    replaced_on: date


class DiscountItem(BaseModel):
    id: int
    brand_code: str
    kind: str
    name: str
    mode: str
    value: float
    unit: str
    applies_to: str
    condition: str
    get_count: int
    starts_on: date | None
    ends_on: date | None


class PriceVersionItem(BaseModel):
    brand_code: str
    version: int
    effective_on: date
    file_name: str
    approved_by: str
    current: bool
    months_old: int
    old: bool


class SchemeItem(BaseModel):
    id: int
    brand_code: str
    brand_name: str
    name: str
    starts_on: date
    ends_on: date
    period: str
    period_kind: str
    target_type: str
    target: float
    benefit_type: str
    benefit_value: float
    gift: str
    last_year_achieved: float
    last_year_target: float
    received: float
    achieved: float
    progress: float
    remaining: float
    days_left: int
    closed: bool
    hit: bool
    on_pace: float
    if_hit: float
    earned: float
    to_come: float


class ServiceItem(BaseModel):
    name: str
    unit: str
    by_class: bool
    flat_price: float
    hatch: float
    sedan: float
    muv: float
    suv: float


class FreeRuleItem(BaseModel):
    min_tyres: int
    follow_up_days: int
    services: list[str]


class Catalogue(BaseModel):
    model_config = ConfigDict(extra="ignore")

    can_change_prices: bool
    can_edit_gst: bool
    see_cost: bool
    see_margin: bool
    brands: list[BrandItem]
    sizes: list[SizeItem]
    gst: list[GstItem]
    gst_history: list[GstHistoryItem]
    products: list[ProductItem]
    discounts: list[DiscountItem]
    versions: list[PriceVersionItem]
    schemes: list[SchemeItem]
    services: list[ServiceItem]
    free_rule: FreeRuleItem
    running_schemes: int
    price_changes: list["PriceChange"] = []
    message: str | None = None


class PriceChangeRow(BaseModel):
    size: str
    pattern: str
    old_invoice: float | None
    new_invoice: float | None
    change_pct: float
    old_rsp: float | None
    new_rsp: float | None


class PriceChange(BaseModel):
    brand_code: str
    from_version: int
    to_version: int
    effective_on: date
    rows: list[PriceChangeRow]


class ProductCreate(BaseModel):
    brand_code: str = Field(max_length=8)
    size: str = Field(max_length=32)
    pattern: str = Field(max_length=40)
    load_index: int
    speed_rating: SpeedRating
    gst_code: str = Field(max_length=16)
    sku: str | None = Field(default=None, max_length=32)
    hsn: str | None = Field(default=None, max_length=32)
    extra_load: bool = False
    basic_dealer_price: Decimal | None = None
    invoice: Decimal | None = None
    rsp: Decimal | None = None
    mrp: Decimal | None = None
    selling: Decimal | None = None

    def cleaned(self) -> "ProductCreate":
        return self.model_copy(
            update={
                "brand_code": self.brand_code.strip(),
                "size": " ".join(self.size.split()),
                "pattern": self.pattern.strip(),
                "gst_code": self.gst_code.strip(),
                "sku": self.sku.strip() if self.sku else None,
                "hsn": self.hsn.strip() if self.hsn else None,
            }
        )


class PriceUpdate(BaseModel):
    invoice: Decimal | None = None
    rsp: Decimal | None = None
    selling: Decimal | None = None
    basic_dealer_price: Decimal | None = None
    mrp: Decimal | None = None
    incentive: Decimal | None = None
    incentive_on_bill: bool | None = None


class DiscountWrite(BaseModel):
    id: int
    mode: DiscountMode
    value: Decimal = Field(ge=0)
    applies_to: SizeGroup
    get_count: int = Field(default=1, ge=1)


class DiscountListWrite(BaseModel):
    rows: list[DiscountWrite]


class PriceListRow(BaseModel):
    product_id: int
    invoice: Decimal | None = None
    rsp: Decimal | None = None
    selling: Decimal | None = None
    basic_dealer_price: Decimal | None = None
    mrp: Decimal | None = None


class PriceListSave(BaseModel):
    effective_on: date
    file_name: str = Field(default="", max_length=160)
    rows: list[PriceListRow]


class ProductDiscountUpdate(BaseModel):
    amount: Decimal | None = None
    mode: Literal["On bill", "After bill"] | None = None
    applies_to: str | None = Field(default=None, max_length=80)
    name: str | None = Field(default=None, max_length=80)


class ProductDiscountCreate(BaseModel):
    brand_code: str = Field(max_length=8)
    name: str = Field(default="", max_length=80)
    applies_to: str = Field(max_length=80)
    amount: Decimal
    unit: Literal["₹/tyre", "%"]
    mode: Literal["On bill", "After bill"]
    starts_on: date | None = None
    ends_on: date | None = None


class SchemeCreate(BaseModel):
    brand_code: str = Field(max_length=8)
    name: str = Field(default="", max_length=120)
    starts_on: date | None = None
    ends_on: date | None = None
    target_type: TargetKind
    target: Decimal | None = None
    benefit: BenefitKind
    benefit_value: Decimal = Field(default=Decimal("0"), ge=0)
    gift: str = Field(default="", max_length=80)
    last_year_achieved: Decimal = Field(default=Decimal("0"), ge=0)


class GstRateUpdate(BaseModel):
    rate: Decimal
    hsn: str = Field(max_length=32)
    effective_from: str = Field(default="", max_length=80)


class ServiceWrite(BaseModel):
    name: str = Field(max_length=40)
    flat_price: Decimal = Field(default=Decimal("0"), ge=0)
    hatch: Decimal = Field(default=Decimal("0"), ge=0)
    sedan: Decimal = Field(default=Decimal("0"), ge=0)
    muv: Decimal = Field(default=Decimal("0"), ge=0)
    suv: Decimal = Field(default=Decimal("0"), ge=0)


class FreeRuleWrite(BaseModel):
    min_tyres: Literal[2, 4, 5]
    follow_up_days: int = Field(ge=0, le=3650)
    services: list[str]


class ServicesUpdate(BaseModel):
    services: list[ServiceWrite]
    free_rule: FreeRuleWrite
