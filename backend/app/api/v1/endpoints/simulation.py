from fastapi import APIRouter, Depends

from app.auth.dependencies import require_module
from app.schemas.simulation import ForecastRequest, ForecastResponse
from app.services.simulation import run_forecast

router = APIRouter(prefix="/simulation")


@router.post(
    "/forecast",
    response_model=ForecastResponse,
    dependencies=[Depends(require_module("simulation"))],
)
def forecast(payload: ForecastRequest) -> ForecastResponse:
    return run_forecast(payload).response
