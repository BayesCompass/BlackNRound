from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> repository root is three parents up.
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Runtime settings. Database credentials come from the environment, not from code."""

    database_url: str
    cors_origins: str = "http://127.0.0.1:4178,http://localhost:4178"
    # Production sets this true. The server does not infer it from the request host.
    cookie_secure: bool = False
    # When empty, authenticated origin checks use cors_origins.
    auth_allowed_origins: str = ""
    # Customer-order mail. Leave host or sender empty to keep sending unconfigured.
    # Credentials stay in the environment. They are never stored in the repository.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_use_tls: bool = True
    # auto uses PDF text and, when installed, Tesseract. none keeps upload and manual entry only.
    invoice_extractor: str = "auto"
    invoice_store_dir: str = ""
    invoice_max_bytes: int = 8 * 1024 * 1024
    # development, test, or production. Local demo mode is refused in production.
    app_env: str = "development"
    # Explicit local demonstration switch. Off unless the environment sets it true.
    local_demo_mode: bool = False

    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def allowed_auth_origins(self) -> set[str]:
        raw = self.auth_allowed_origins.strip() or self.cors_origins
        return {origin.strip() for origin in raw.split(",") if origin.strip()}


settings = Settings()


def demo_mode_enabled() -> bool:
    """Local demo mode is on only when it is explicitly enabled outside production."""
    if not settings.local_demo_mode:
        return False
    if settings.app_env.strip().lower() == "production" or settings.cookie_secure:
        return False
    return True


def assert_demo_mode_allowed() -> None:
    """Refuse to start when local demo mode is requested for a production deployment."""
    if settings.local_demo_mode and (settings.app_env.strip().lower() == "production" or settings.cookie_secure):
        raise RuntimeError("Local demo mode cannot be enabled in production.")
