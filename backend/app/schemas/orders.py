from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class OpeningLineIn(BaseModel):
    product_id: int
    quantity: int = 0
    unit_cost: Decimal | None = None
    dot: str = Field(default="", max_length=16)


class OpeningStockIn(BaseModel):
    idempotency_key: str = Field(min_length=1, max_length=80)
    lines: list[OpeningLineIn]


class PurchaseOrderLineIn(BaseModel):
    product_id: int
    quantity: int
    unit_cost: Decimal


class PurchaseOrderIn(BaseModel):
    idempotency_key: str = Field(min_length=1, max_length=80)
    supplier_id: int
    ordered_at: datetime | None = None
    expected_at: datetime | None = None
    notes: str = Field(default="", max_length=400)
    status: str = "Draft"
    lines: list[PurchaseOrderLineIn]


class PurchaseOrderUpdate(BaseModel):
    expected_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=400)
    lines: list[PurchaseOrderLineIn] | None = None


class OrderStatusIn(BaseModel):
    status: str = Field(max_length=32)
    detail: str = Field(default="", max_length=240)


class OrderPaymentIn(BaseModel):
    idempotency_key: str = Field(min_length=1, max_length=80)
    amount: Decimal
    mode: str = Field(max_length=20)
    reference: str = Field(default="", max_length=80)


class SalesOrderLineIn(BaseModel):
    product_id: int
    quantity: int
    unit_price: Decimal


class SalesOrderIn(BaseModel):
    idempotency_key: str = Field(min_length=1, max_length=80)
    customer_id: int | None = None
    customer_name: str = Field(max_length=120)
    phone: str | None = Field(default=None, max_length=20)
    email: str = Field(default="", max_length=160)
    company_name: str = Field(default="", max_length=160)
    customer_details: str = Field(default="", max_length=400)
    segment: str = Field(default="Private", max_length=20)
    ordered_at: datetime | None = None
    fulfil_at: datetime | None = None
    notes: str = Field(default="", max_length=400)
    discount_percent: Decimal = Decimal("0")
    discount_reason: str = Field(default="", max_length=40)
    payment_pending: bool = False
    lines: list[SalesOrderLineIn]


class SalesOrderUpdate(BaseModel):
    customer_id: int | None = None
    customer_name: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=20)
    email: str | None = Field(default=None, max_length=160)
    company_name: str | None = Field(default=None, max_length=160)
    customer_details: str | None = Field(default=None, max_length=400)
    fulfil_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=400)
    discount_percent: Decimal | None = None
    discount_reason: str | None = Field(default=None, max_length=40)
    lines: list[SalesOrderLineIn] | None = None


class SalesOrderEmailIn(BaseModel):
    idempotency_key: str = Field(min_length=1, max_length=80)


class SalesOrderBillIn(BaseModel):
    payment_mode: str = Field(default="Cash", max_length=20)
