"""Encrypts secrets before they are stored (authenticator secret, later API tokens)."""

from cryptography.fernet import Fernet

from app.config import get_settings


def encrypt(text: str) -> str:
    return Fernet(get_settings().encryption_key).encrypt(text.encode()).decode()


def decrypt(token: str) -> str:
    return Fernet(get_settings().encryption_key).decrypt(token.encode()).decode()
