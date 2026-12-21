from typing import Literal

from pydantic import BaseModel, Field, field_validator

Filing = Literal["Monthly", "Quarterly"]


class GstSave(BaseModel):
    gst_filing: Filing
    ca_name: str = Field(default="", max_length=120)
    ca_email: str = Field(default="", max_length=160)

    @field_validator("ca_name", "ca_email")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()
