class AuthFailure(Exception):
    """A sign-in or permission failure. The detail is safe to show to the caller."""

    def __init__(
        self,
        status_code: int,
        detail: str,
        *,
        clear_cookie: bool = False,
        code: str | None = None,
    ) -> None:
        self.status_code = status_code
        self.detail = detail
        self.clear_cookie = clear_cookie
        self.code = code
        super().__init__(detail)
