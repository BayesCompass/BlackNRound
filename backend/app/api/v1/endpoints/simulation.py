from fastapi import APIRouter

from app.schemas.simulation import ForecastRequest, ForecastResponse
from app.services.simulation import run_forecast

router = APIRouter(prefix="/simulation")


@router.post("/forecast", response_model=ForecastResponse)
def forecast(payload: ForecastRequest) -> ForecastResponse:
    return run_forecast(payload).response
