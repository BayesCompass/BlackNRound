import logging

from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.api.middleware import FetchSiteMiddleware
from app.api.v1.router import api_router
from app.auth.errors import AuthFailure
from app.auth.sessions import clear_session_cookie
from app.core.config import assert_demo_mode_allowed, settings

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    assert_demo_mode_allowed()
    app = FastAPI(title="Black'N'Round", version="0.1.0")
    # Added last so CORS remains the outermost middleware.
    app.add_middleware(FetchSiteMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(SQLAlchemyError)
    async def database_unavailable(_request: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.error("Database error: %s", type(exc).__name__)
        return JSONResponse(status_code=503, content={"detail": "Database unavailable."})

    @app.exception_handler(AuthFailure)
    async def auth_failure(_request: Request, exc: AuthFailure) -> JSONResponse:
        body: dict[str, str] = {"detail": exc.detail}
        if exc.code:
            body["code"] = exc.code
        response = JSONResponse(status_code=exc.status_code, content=body)
        if exc.clear_cookie:
            clear_session_cookie(response)
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        secret_fields = {"password", "current_password", "new_password", "temporary_password"}
        details = jsonable_encoder(exc.errors())
        for item in details:
            location = item.get("loc") or ()
            if any(part in secret_fields for part in location):
                item.pop("input", None)
        return JSONResponse(status_code=422, content={"detail": details})

    app.include_router(api_router, prefix="/api/v1")
    return app


app = create_app()
