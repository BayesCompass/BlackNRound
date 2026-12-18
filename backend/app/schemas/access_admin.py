import re
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator, model_validator

from app.schemas.auth import _password_rule

_MOBILE = r"^[6-9][0-9]{9}$"
RoleName = Literal["owner", "manager", "counter", "accounts"]
LocationType = Literal["store", "godown"]


def _clean_name(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Enter a name.")
    return cleaned


def _clean_email(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) > 254 or re.fullmatch(r".+@.+\..+", cleaned) is None:
        raise ValueError("Enter a valid email.")
    return cleaned


class StaffMember(BaseModel):
    """A person on the staff list. The password hash and session token are not fields."""

    id: int
    name: str
    mobile: str
    email: str | None
    role: str
    all_locations: bool
    location_ids: list[int]
    is_active: bool
    must_change_password: bool


class StaffCreated(StaffMember):
    temporary_password: str | None = None


class StaffList(BaseModel):
    items: list[StaffMember]


class StaffCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    mobile: str = Field(pattern=_MOBILE)
    email: str | None = None
    role: RoleName
    all_locations: bool = True
    location_ids: list[int] = Field(default_factory=list)
    password: str | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        return _clean_name(value)

    @field_validator("email")
    @classmethod
    def strip_email(cls, value: str | None) -> str | None:
        return _clean_email(value)

    @field_validator("password")
    @classmethod
    def password_length(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _password_rule(value)


class StaffUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    email: str | None = None
    role: RoleName | None = None
    all_locations: bool | None = None
    location_ids: list[int] | None = None
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _clean_name(value)

    @field_validator("email")
    @classmethod
    def strip_email(cls, value: str | None) -> str | None:
        return _clean_email(value)


class LocationRead(BaseModel):
    id: int
    code: str
    name: str
    location_type: str
    is_active: bool
    is_main: bool
    address: str = ""
    distance_km: Decimal | None = None
    supplies_location_id: int | None = None
    supplies_name: str | None = None
    rent: int = 0
    power: int = 0
    staff: int = 0
    other: int = 0
    tyre_count: int = 0
    stock_value: float = 0
    lots_recorded: bool = False
    message: str | None = None

    @field_serializer("distance_km")
    def serialize_distance(self, value: Decimal | None) -> str | None:
        if value is None:
            return None
        return format(value.normalize(), "f")


class LocationList(BaseModel):
    items: list[LocationRead]


class LocationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    location_type: LocationType
    address: str = ""
    distance_km: Decimal | None = Field(default=None, ge=0, max_digits=8, decimal_places=2)
    supplies_location_id: int | None = None
    rent: int = Field(default=0, ge=0, le=100_000_000)
    power: int = Field(default=0, ge=0, le=100_000_000)
    staff: int = Field(default=0, ge=0, le=100_000_000)
    other: int = Field(default=0, ge=0, le=100_000_000)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        return _clean_name(value)

    @field_validator("address")
    @classmethod
    def strip_address(cls, value: str) -> str:
        return value.strip()


class LocationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    location_type: LocationType | None = None
    is_active: bool | None = None
    address: str | None = None
    distance_km: Decimal | None = Field(default=None, ge=0, max_digits=8, decimal_places=2)
    supplies_location_id: int | None = None
    rent: int | None = Field(default=None, ge=0, le=100_000_000)
    power: int | None = Field(default=None, ge=0, le=100_000_000)
    staff: int | None = Field(default=None, ge=0, le=100_000_000)
    other: int | None = Field(default=None, ge=0, le=100_000_000)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _clean_name(value)

    @field_validator("address")
    @classmethod
    def strip_address(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip()


class DiscountRead(BaseModel):
    model_config = ConfigDict()

    owner_percent: Decimal
    manager_percent: Decimal
    counter_percent: Decimal
    accounts_percent: Decimal

    @field_serializer("owner_percent", "manager_percent", "counter_percent", "accounts_percent")
    def serialize_percent(self, value: Decimal) -> str:
        return format(value, "f")


class DiscountUpdate(BaseModel):
    owner_percent: Decimal = Field(ge=0, le=50, max_digits=5, decimal_places=2)
    manager_percent: Decimal = Field(ge=0, le=50, max_digits=5, decimal_places=2)
    counter_percent: Decimal = Field(ge=0, le=50, max_digits=5, decimal_places=2)
    accounts_percent: Decimal | None = Field(default=None, ge=0, le=0, max_digits=5, decimal_places=2)

    @model_validator(mode="after")
    def caps_stay_ordered(self) -> "DiscountUpdate":
        if self.manager_percent > self.owner_percent:
            raise ValueError("The manager cap cannot be above the owner cap.")
        if self.counter_percent > self.owner_percent:
            raise ValueError("The counter cap cannot be above the owner cap.")
        if self.accounts_percent not in (None, Decimal("0"), Decimal("0.0"), Decimal("0.00")):
            raise ValueError("Accounts stays at 0%.")
        return self


class ActivityItem(BaseModel):
    id: int
    action: str
    detail: str | None
    created_at: datetime
    actor_user_id: int | None
    actor_name: str | None
    actor_role: str | None = None
    subject_user_id: int | None
    subject_name: str | None


class ActivityPage(BaseModel):
    items: list[ActivityItem]
    total: int
    limit: int
    offset: int
