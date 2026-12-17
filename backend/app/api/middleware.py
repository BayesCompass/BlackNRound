from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.auth.sessions import SESSION_COOKIE
from app.core.config import settings

# Browsers send Sec-Fetch-Site on cross-site requests. Same-origin calls and
# non-browser clients (which omit the header) are allowed. A present value
# other than same-origin or none is refused for state-changing methods.
_WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
_ALLOWED_SITES = {"same-origin", "none"}


class FetchSiteMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.method in _WRITE_METHODS:
            site = request.headers.get("sec-fetch-site")
            if site is not None and site not in _ALLOWED_SITES:
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Cross-site requests are not allowed."},
                )
            # A session cookie makes this an authenticated write. The allowlist
            # is configuration, not the Host header and not the request URL.
            if request.cookies.get(SESSION_COOKIE):
                origin = request.headers.get("origin")
                allowed = settings.allowed_auth_origins
                origin_rejected = origin is not None and origin not in allowed
                same_origin_without_origin = site == "same-origin" and origin not in allowed
                if origin_rejected or same_origin_without_origin:
                    return JSONResponse(
                        status_code=403,
                        content={"detail": "This origin is not allowed."},
                    )
        return await call_next(request)
