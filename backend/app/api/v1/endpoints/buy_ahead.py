from fastapi import APIRouter, Depends

from app.auth.dependencies import require_module
from app.schemas.buy_ahead import BuyAheadRequest, BuyAheadResponse
from app.services.buy_ahead import run_buy_ahead

router = APIRouter(prefix="/simulation")


@router.post(
    "/buy-ahead",
    response_model=BuyAheadResponse,
    response_model_exclude_none=True,
    dependencies=[Depends(require_module("simulation"))],
)
def buy_ahead(payload: BuyAheadRequest) -> BuyAheadResponse:
    return run_buy_ahead(payload)
