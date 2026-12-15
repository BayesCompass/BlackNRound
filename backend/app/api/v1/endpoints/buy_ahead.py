from fastapi import APIRouter

from app.schemas.buy_ahead import BuyAheadRequest, BuyAheadResponse
from app.services.buy_ahead import run_buy_ahead

router = APIRouter(prefix="/simulation")


@router.post("/buy-ahead", response_model=BuyAheadResponse, response_model_exclude_none=True)
def buy_ahead(payload: BuyAheadRequest) -> BuyAheadResponse:
    return run_buy_ahead(payload)
