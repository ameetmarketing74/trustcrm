"""Settings, read from the environment or the .env file at the repo root."""

from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from cryptography.fernet import Fernet
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url

REPO_ROOT = Path(__file__).resolve().parents[2]
ADMIN_DIR = REPO_ROOT / "admin"
TAG_FILE = REPO_ROOT / "tracking-tag" / "src" / "t.js"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


class Settings(BaseSettings):
    # hide_input_in_errors keeps secrets out of start-up error messages.
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env", extra="ignore", hide_input_in_errors=True
    )

    database_url: str
    session_secret: str
    encryption_key: str
    app_base_url: str = "http://localhost:8000"
    timezone: str = "Asia/Kolkata"
    # How many proxies the host puts in front of the app. Needed to see each
    # visitor's own address for rate limits. TODO(open-question #3): set for the host.
    trusted_proxy_hops: int = Field(default=0, ge=0, le=5)

    @field_validator("session_secret")
    @classmethod
    def _long_secret(cls, value: str) -> str:
        if len(value) < 32:
            raise ValueError("SESSION_SECRET must be a random value of 32+ characters")
        return value

    @field_validator("encryption_key")
    @classmethod
    def _fernet_key(cls, value: str) -> str:
        try:
            Fernet(value)
        except ValueError:
            raise ValueError("ENCRYPTION_KEY must be a Fernet key (see README)") from None
        return value

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, value: str) -> str:
        ZoneInfo(value)
        return value

    @model_validator(mode="after")
    def _https_when_public(self) -> "Settings":
        url = urlsplit(self.app_base_url)
        if url.scheme != "https" and url.hostname not in LOCAL_HOSTS:
            raise ValueError("APP_BASE_URL must start with https:// unless it is localhost")
        return self

    @property
    def secure_cookies(self) -> bool:
        """Off only for http://localhost, where some browsers drop Secure cookies."""
        return self.app_base_url.startswith("https://")

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    @property
    def sqlalchemy_url(self) -> URL:
        """Use psycopg 3, and insist on TLS for any database that isn't local."""
        url = make_url(self.database_url)
        if url.drivername in {"postgres", "postgresql"}:
            url = url.set(drivername="postgresql+psycopg")
        if url.drivername != "postgresql+psycopg":
            raise ValueError("DATABASE_URL must be a Postgres connection string")
        strong = {"require", "verify-ca", "verify-full"}
        if url.host not in LOCAL_HOSTS and url.query.get("sslmode") not in strong:
            url = url.update_query_dict({"sslmode": "require"})
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
