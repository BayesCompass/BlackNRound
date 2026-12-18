from pydantic import BaseModel, Field


class AnalyticsCallCreate(BaseModel):
    call_key: str = Field(min_length=1, max_length=80)
    outcome: str = Field(min_length=1, max_length=20)
