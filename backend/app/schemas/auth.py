from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

_MOBILE = r"^[6-9][0-9]{9}$"


def _password_rule(value: str) -> str:
    if len(value) < 12:
        raise ValueError("Use at least 12 characters.")
    if len(value) > 200:
        raise ValueError("Use at most 200 characters.")
    return value


class BootstrapStatus(BaseModel):
    available: bool


class BootstrapRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    mobile: str = Field(pattern=_MOBILE)
    password: str

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Enter the person's name.")
        return cleaned

    @field_validator("password")
    @classmethod
    def password_length(cls, value: str) -> str:
        return _password_rule(value)


class LoginRequest(BaseModel):
    mobile: str = Field(pattern=_MOBILE)
    password: str = Field(min_length=1, max_length=200)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def new_password_length(cls, value: str) -> str:
        return _password_rule(value)


class MeResponse(BaseModel):
    model_config = ConfigDict(ser_json_timedelta="iso8601")

    id: int
    name: str
    mobile: str
    role: str
    all_locations: bool
    location_ids: list[int]
    discount_cap: Decimal
    must_change_password: bool
    modules: list[str]
    actions: list[str]
    capabilities: dict[str, object]
    trade_name: str = ""
    short_code: str = ""
    logo: str | None = None

    @field_serializer("discount_cap")
    def serialize_cap(self, value: Decimal) -> str:
        return format(value, "f")
