from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

PaymentMode = Literal["Cash", "UPI", "Card", "Bank transfer", "Cheque"]
Adjustment = Literal["Against invoice", "On account"]
ExpenseHead = Literal[
    "Staff tea & food",
    "Fuel & conveyance",
    "Loading & freight",
    "Shop upkeep",
    "Staff advance",
    "Other",
]


class PurchaseLineIn(BaseModel):
    product_id: int
    description: str = Field(default="", max_length=200)
    quantity: int
    rate: Decimal
    trade_percent: Decimal = Decimal("0")
    dot: str = Field(default="", max_length=16)
    location_id: int
    purchase_order_line_id: int | None = None
    hsn: str = Field(default="", max_length=32)
    gst_rate: Decimal | None = None


class PurchaseInvoiceIn(BaseModel):
    supplier_id: int
    invoice_number: str = Field(max_length=80)
    invoice_date: date
    paid_now: bool = False
    purchase_order_id: int | None = None
    due_date: date | None = None
    document_id: int | None = None
    idempotency_key: str = Field(default="", max_length=80)
    lines: list[PurchaseLineIn]


class PaymentIn(BaseModel):
    amount: Decimal
    mode: PaymentMode
    reference: str = Field(default="", max_length=80)

    @field_validator("mode", mode="before")
    @classmethod
    def bank_transfer_spelling(cls, value: object) -> object:
        if value == "Bank Transfer":
            return "Bank transfer"
        return value


class CreditNoteIn(BaseModel):
    supplier_id: int
    reference: str = Field(default="", max_length=80)
    reason: str = Field(max_length=80)
    amount: Decimal
    adjustment: Adjustment
    purchase_invoice_id: int | None = None
    scheme_id: int | None = None


class ExpenseIn(BaseModel):
    head: ExpenseHead
    amount: Decimal
    note: str = Field(default="", max_length=200)


class InvoiceItem(BaseModel):
    id: int
    supplier_id: int
    supplier_name: str
    brand_code: str
    brand_name: str
    brand_color: str
    invoice_number: str
    invoice_date: date
    due_date: date
    location_name: str
    quantity: int
    taxable: float
    gst: float
    total: float
    paid: float
    balance: float
    paid_on: date | None
    status: str
    cash_discount_percent: float
    interstate: bool
    prompt_save: float
    purchase_order_id: int | None = None
    purchase_order_number: str | None = None


class Kpis(BaseModel):
    open_balance: float
    open_count: int
    overdue_balance: float
    overdue_count: int
    due_soon_balance: float
    due_soon_count: int
    cash_discount: float
    cash_discount_count: int


class CreditNoteItem(BaseModel):
    id: int
    supplier_name: str
    brand_name: str
    reference: str
    reason: str
    against: str
    taxable: float
    gst: float
    amount: float
    adjustment: str
    note_date: date


class ExpectedNote(BaseModel):
    supplier_id: int | None
    supplier_name: str
    brand_code: str
    brand_name: str
    reason: str
    detail: str
    amount: float
    expected_by: date
    late_days: int
    scheme_id: int | None
    invoice_id: int | None


class SupplierOption(BaseModel):
    id: int
    name: str
    gstin: str
    credit_days: int
    brands: list[str]


class LocationOption(BaseModel):
    id: int
    name: str
    location_type: str


class ProductOption(BaseModel):
    id: int
    brand_code: str
    brand_name: str
    size: str
    pattern: str
    invoice: float
    trade_percent: float
    gst_rate: float
    hsn: str = ""


class ReasonOption(BaseModel):
    name: str
    with_gst: bool


class ReasonGroup(BaseModel):
    group: str
    items: list[ReasonOption]


class InwardBoard(BaseModel):
    invoices: list[InvoiceItem]
    kpis: Kpis
    credit_notes: list[CreditNoteItem]
    expected: list[ExpectedNote]
    expected_late: int
    kept_on_account: float
    suppliers: list[SupplierOption]
    locations: list[LocationOption]
    products: list[ProductOption]
    reasons: list[ReasonGroup]
    expense_heads: list[str]
    home_gstin: str = ""
    message: str | None = None
