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
