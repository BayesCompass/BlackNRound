from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

from app.setup_defaults import PAYMENT_METHODS

PaymentMethod = Literal["bank", "upi", "cash", "other"]
StepStatus = Literal["pending", "skipped", "completed"]
SetupStatus = Literal["in_progress", "completed"]


def _clean_amount(value: Decimal | None) -> Decimal | None:
    if value is None:
        return None
    if value < 0:
        raise ValueError("Amount cannot be negative.")
    if value > Decimal("99999999.99"):
        raise ValueError("Amount is too large.")
    exponent = value.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -2:
        raise ValueError("Use at most two decimal places.")
    return value.quantize(Decimal("0.01"))


class ExpenseWrite(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    amount: Decimal | None = None
    due_day: int = Field(ge=1, le=31)
    payment_method: PaymentMethod
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Enter a name.")
        return cleaned

    @field_validator("amount")
    @classmethod
    def check_amount(cls, value: Decimal | None) -> Decimal | None:
        return _clean_amount(value)

    @field_validator("payment_method")
    @classmethod
    def check_method(cls, value: str) -> str:
        if value not in PAYMENT_METHODS:
            raise ValueError("Choose a payment method.")
        return value


class ExpenseCreate(ExpenseWrite):
    pass


class ExpenseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str | None
    name: str
    amount: Decimal | None
    due_day: int
    payment_method: PaymentMethod
    currency_code: str
    is_optional: bool
    is_system: bool
    is_active: bool
    sort_order: int
    updated_at: datetime

    @field_serializer("amount")
    def serialize_amount(self, value: Decimal | None) -> str | None:
        if value is None:
            return None
        return f"{value.quantize(Decimal('0.01')):.2f}"


class StepRead(BaseModel):
    step_key: str
    title: str
    description: str
    position: int
    status: StepStatus
    path: str


class SetupProgress(BaseModel):
    total: int
    completed: int
    skipped: int
    pending: int


class SetupSnapshot(BaseModel):
    status: SetupStatus
    progress: SetupProgress
    steps: list[StepRead]
    expenses: list[ExpenseRead]
