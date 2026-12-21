from decimal import Decimal

from pydantic import BaseModel, Field


class BillLineIn(BaseModel):
    product_id: int
    quantity: int
    price: Decimal


class BillServiceIn(BaseModel):
    name: str
    charge: bool | None = None


class BillCreate(BaseModel):
    idempotency_key: str = Field(min_length=1, max_length=80)
    customer_id: int | None = None
    phone: str | None = None
    name: str | None = None
    segment: str | None = None
    vehicle_no: str | None = None
    model: str | None = None
    odometer: int | None = None
    payment_mode: str | None = None
    paid_amount: Decimal | None = None
    email: str | None = None
    customer_gstin: str | None = None
    discount_percent: Decimal | None = None
    discount_reason: str | None = None
    requirement_size: str | None = None
    requirement_qty: int | None = None
    current_tyre: str | None = None
    condition: str | None = None
    usage: str | None = None
    wants: str | None = None
    lines: list[BillLineIn] = []
    services: list[BillServiceIn] = []


class LostSaleCreate(BaseModel):
    customer_id: int | None = None
    phone: str | None = None
    name: str | None = None
    size: str | None = None
    quantity: int | None = None
    reason: str | None = None
    vehicle_no: str | None = None


class ComplaintCreate(BaseModel):
    customer_id: int | None = None
    phone: str | None = None
    name: str | None = None
    brand_code: str | None = None
    size: str | None = None
    sales_bill_id: int | None = None
    sales_bill_line_id: int | None = None
    reason: str | None = None
    note: str | None = None


class ComplaintUpdate(BaseModel):
    status: str | None = None
    resolution: str | None = None
