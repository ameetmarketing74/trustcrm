"""Tests run on a throwaway local Postgres database, which they wipe."""

import os
import re

from cryptography.fernet import Fernet
from sqlalchemy.engine import make_url

TEST_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/one_crm_test"
)
_url = make_url(TEST_URL)
if _url.host not in {"localhost", "127.0.0.1"} or not (_url.database or "").endswith("_test"):
    raise SystemExit("Tests wipe their database: use a local one with a name ending in _test.")

# Set before the app is imported. These win over anything in .env.
os.environ.update(
    DATABASE_URL=TEST_URL,
    SESSION_SECRET="test-only-" + "x" * 40,
    ENCRYPTION_KEY=Fernet.generate_key().decode(),
    APP_BASE_URL="http://localhost:8000",
    TIMEZONE="Asia/Kolkata",
)

from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlmodel import Session  # noqa: E402

from app.db import get_engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AdminUser  # noqa: E402
from app.services import auth, crypto  # noqa: E402

EMAIL = "admin@example.com"
PASSWORD = "correct horse battery"
TOTP_SECRET = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config(Path(__file__).parents[1] / "alembic.ini")


@pytest.fixture(scope="session", autouse=True)
def database(alembic_config: Config) -> None:
    with get_engine().begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    command.upgrade(alembic_config, "head")


@pytest.fixture
def session(database: None):
    with get_engine().begin() as connection:
        connection.execute(text("TRUNCATE admin_users, audit_log, properties, contacts CASCADE"))
    with Session(get_engine()) as db_session:
        yield db_session


@pytest.fixture
def admin(session: Session) -> AdminUser:
    user = AdminUser(
        email=EMAIL,
        password_hash=auth.hash_password(PASSWORD),
        totp_secret_encrypted=crypto.encrypt(TOTP_SECRET),
    )
    session.add(user)
    session.commit()
    return user


@pytest.fixture
def client(session: Session) -> TestClient:
    return TestClient(app, base_url="http://localhost:8000", follow_redirects=False)


def csrf_from(html: str) -> str:
    found = re.search(r'name="csrf_token" value="([0-9a-f]+)"', html)
    assert found, "no CSRF token on the page"
    return found.group(1)
