"""Settings checks and the create-admin / reset-admin commands."""

import pyotp
import pytest
from cryptography.fernet import Fernet
from pydantic import ValidationError
from sqlmodel import select

from app import cli
from app.config import Settings
from app.models import AdminUser
from app.services import crypto

GOOD = {
    "database_url": "postgresql://u:p@db.example.com/crm",
    "session_secret": "s" * 40,
    "encryption_key": Fernet.generate_key().decode(),
}


def make(**changes) -> Settings:
    return Settings(_env_file=None, **{**GOOD, **changes})


def test_remote_database_always_uses_tls():
    for url in (GOOD["database_url"], GOOD["database_url"] + "?sslmode=disable"):
        found = make(database_url=url).sqlalchemy_url
        assert found.drivername == "postgresql+psycopg"
        assert found.query["sslmode"] == "require"
    strict = make(database_url=GOOD["database_url"] + "?sslmode=verify-full").sqlalchemy_url
    assert strict.query["sslmode"] == "verify-full"


@pytest.mark.parametrize(
    "bad",
    [
        {"session_secret": "change-me"},
        {"encryption_key": "generate-a-fernet-key"},
        {"app_base_url": "http://crm.example.com"},
    ],
)
def test_unsafe_settings_are_refused_without_printing_them(bad):
    with pytest.raises(ValidationError) as error:
        make(**bad)
    assert "change-me" not in str(error.value)


def answer_prompts(monkeypatch, password):
    """Types the answers a person would, reading the shown secret to make the code."""
    secret = pyotp.random_base32()
    monkeypatch.setattr(cli.pyotp, "random_base32", lambda: secret)
    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt: password)
    monkeypatch.setattr(
        "builtins.input",
        lambda prompt: "Admin@Example.com" if "Email" in prompt else pyotp.TOTP(secret).now(),
    )
    return secret


def test_create_then_reset_admin(session, monkeypatch):
    secret = answer_prompts(monkeypatch, "a long password")
    assert cli.create_admin(session) == 0
    user = session.exec(select(AdminUser)).one()
    assert user.email == "admin@example.com"
    assert crypto.decrypt(user.totp_secret_encrypted) == secret
    assert "a long password" not in user.password_hash
    old_hash, old_version = user.password_hash, user.session_version

    assert cli.create_admin(session) == 1  # only ever one admin

    answer_prompts(monkeypatch, "another password")
    assert cli.reset_admin(session) == 0
    session.refresh(user)
    assert user.password_hash != old_hash
    assert user.session_version == old_version + 1


def test_reset_without_an_admin(session):
    assert cli.reset_admin(session) == 1
