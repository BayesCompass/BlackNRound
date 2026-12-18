from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import require_module
from app.db.session import get_db
from app.models.access import User
from app.schemas.analytics import AnalyticsCallCreate
from app.services import analytics_read

router = APIRouter()


@router.get("/analytics")
def read_analytics(
    tab: str | None = Query(default=None),
    period: str = Query(default="fy"),
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
    brand: str = Query(default="all"),
    size: str = Query(default="all"),
    weekday: str = Query(default="all"),
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("analytics")),
) -> dict:
    return analytics_read.read_analytics(
        db,
        actor,
        tab=tab,
        period=period,
        start=start,
        end=end,
        brand=brand,
        size=size,
        weekday=weekday,
    )


@router.post("/analytics/calls")
def log_call(
    payload: AnalyticsCallCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_module("analytics")),
) -> dict:
    return analytics_read.log_call(db, actor, payload.call_key, payload.outcome)
