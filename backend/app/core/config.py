"""Application settings, read from the environment or ``backend/.env``."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    database_url: str
    # No default on purpose: a guessable signing key would let anyone forge a session.
    jwt_secret: str = Field(min_length=32)
    access_token_minutes: int = Field(default=60 * 24 * 7, gt=0)
    # Must stay true wherever the app is served over HTTPS.
    cookie_secure: bool = True
    # Comma separated. Empty when the frontend is served from the same origin.
    cors_origins: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
