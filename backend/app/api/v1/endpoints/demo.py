from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import demo_mode_enabled

router = APIRouter()


class DemoModeResponse(BaseModel):
    enabled: bool


@router.get("/demo-mode", response_model=DemoModeResponse)
def read_demo_mode() -> DemoModeResponse:
    return DemoModeResponse(enabled=demo_mode_enabled())
