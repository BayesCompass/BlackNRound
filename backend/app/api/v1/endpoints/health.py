import logging

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.health import HealthResponse

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def read_health(db: Session = Depends(get_db)) -> HealthResponse | JSONResponse:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.error("Database health check failed")
        db.rollback()
        body = HealthResponse(
            status="degraded",
            service="black-n-round-api",
            database="unavailable",
        )
        return JSONResponse(status_code=503, content=body.model_dump())
    return HealthResponse(status="ok", service="black-n-round-api", database="ok")
