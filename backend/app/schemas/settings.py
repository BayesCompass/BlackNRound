from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Filing = Literal["Monthly", "Quarterly"]


class BusinessRead(BaseModel):
    trade_name: str
    legal_name: str
    gstin: str
    phone: str
    email: str
    address: str
    logo: str | None
    short_code: str
    home_state: str
    gst_filing: str
    ca_name: str
    ca_email: str
    message: str | None = None


class BusinessUpdate(BaseModel):
    trade_name: str = Field(max_length=160)
    legal_name: str = Field(default="", max_length=160)
    gstin: str = Field(max_length=15)
    phone: str = Field(default="", max_length=80)
    email: str = Field(default="", max_length=160)
    address: str = ""

    @field_validator("trade_name", "legal_name", "phone", "email", "address")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("gstin")
    @classmethod
    def strip_gstin(cls, value: str) -> str:
        return value.upper().replace(" ", "")


class GstUpdate(BaseModel):
    gst_filing: Filing
    ca_name: str = Field(default="", max_length=120)
    ca_email: str = Field(default="", max_length=160)

    @field_validator("ca_name", "ca_email")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class LogoUpdate(BaseModel):
    logo: str = Field(min_length=1, max_length=600_000)


class SupplierRead(BaseModel):
    id: int
    name: str
    gstin: str
    contact: str
    phone: str
    email: str
    credit_days: int
    brands: list[str]
    home_state: str
    message: str | None = None


class SupplierList(BaseModel):
    items: list[SupplierRead]


class SupplierWrite(BaseModel):
    name: str = Field(max_length=160)
    gstin: str = Field(default="", max_length=15)
    contact: str = Field(default="", max_length=120)
    phone: str = Field(default="", max_length=40)
    email: str = Field(default="", max_length=160)
    credit_days: int = Field(default=30, ge=0, le=3650)
    brands: list[str] = Field(default_factory=list)

    @field_validator("credit_days", mode="before")
    @classmethod
    def whole_credit_days(cls, value: object) -> int:
        if isinstance(value, bool) or not isinstance(value, int) or value < 0 or value > 3650:
            raise ValueError("Enter credit days as a whole number, 0 or more.")
        return value

    @field_validator("name", "contact", "phone", "email")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("gstin")
    @classmethod
    def strip_gstin(cls, value: str) -> str:
        return value.upper().replace(" ", "")


class WizardFinish(BaseModel):
    trade_name: str = Field(max_length=160)
    legal_name: str = Field(default="", max_length=160)
    gstin: str = Field(max_length=15)
    phone: str = Field(default="", max_length=80)
    address: str
    owner_name: str = Field(max_length=120)
    owner_mobile: str = Field(max_length=40)
    owner_email: str = Field(default="", max_length=254)
    shop_name: str = Field(default="", max_length=120)
    godown_names: list[str] = Field(default_factory=list)
    gst_filing: Filing
    ca_name: str = Field(default="", max_length=120)
    ca_email: str = Field(default="", max_length=160)

    @field_validator(
        "trade_name",
        "legal_name",
        "phone",
        "address",
        "owner_name",
        "owner_mobile",
        "owner_email",
        "shop_name",
        "ca_name",
        "ca_email",
    )
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("gstin")
    @classmethod
    def strip_gstin(cls, value: str) -> str:
        return value.upper().replace(" ", "")

    @field_validator("godown_names")
    @classmethod
    def strip_godowns(cls, value: list[str]) -> list[str]:
        return [item.strip() for item in value if item.strip()]


class BillingRulesUpdate(BaseModel):
    bill_prefix: str = Field(max_length=24)
    next_bill_number: int = Field(ge=1, le=999999)
    bill_footer: str = Field(max_length=240)
    owner_percent: Decimal = Field(ge=0, le=50, max_digits=5, decimal_places=2)
    manager_percent: Decimal = Field(ge=0, le=50, max_digits=5, decimal_places=2)
    counter_percent: Decimal = Field(ge=0, le=50, max_digits=5, decimal_places=2)

    @field_validator("bill_prefix", "bill_footer")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def limits_stay_under_owner(self) -> "BillingRulesUpdate":
        if self.manager_percent > self.owner_percent or self.counter_percent > self.owner_percent:
            raise ValueError("Manager and counter limits can’t be above the owner’s.")
        return self
