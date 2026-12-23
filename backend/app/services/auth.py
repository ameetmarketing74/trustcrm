"""Login rules: password, then an authenticator code, with a lock after repeated misses.

TODO(open-question #7): Amit has not yet chosen between an authenticator app and an
email code. The chunk 1 prompt names the authenticator app, so that is what is built.
Only `check_code` and the CLI set-up change if he picks email.
"""

import time
from datetime import timedelta
from functools import lru_cache

import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlmodel import Session, select

from app.models import AdminUser
from app.models.base import utcnow
from app.services import audit, crypto

MAX_FAILURES = 5
LOCK_TIME = timedelta(minutes=15)
MIN_PASSWORD_LENGTH = 12
TOTP_STEP_SECONDS = 30

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


@lru_cache
def _dummy_hash() -> str:
    return _hasher.hash("no such user")


def _password_matches(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def _is_locked(user: AdminUser) -> bool:
    return user.locked_until is not None and user.locked_until > utcnow()


def _record_failure(session: Session, user: AdminUser) -> None:
    user.failed_attempts += 1
    if user.failed_attempts >= MAX_FAILURES:
        user.failed_attempts = 0
        user.locked_until = utcnow() + LOCK_TIME
        audit.record(
            session, actor="system", action="login_locked", entity="admin_user", entity_id=user.id
        )
    session.commit()


def check_password(session: Session, email: str, password: str) -> AdminUser | None:
    """First step. The row lock makes parallel guesses count one at a time."""
    user = session.exec(
        select(AdminUser).where(AdminUser.email == email.strip().lower()).with_for_update()
    ).first()
    if user is None:
        # Same work as a real check, so timing doesn't reveal which emails exist.
        _password_matches(_dummy_hash(), password)
        return None
    matches = _password_matches(user.password_hash, password)
    if _is_locked(user):
        return None
    if not matches:
        _record_failure(session, user)
        return None
    # Failures are cleared only after the code too, so knowing the password
    # doesn't buy unlimited guesses at the code.
    session.commit()
    return user


def matching_step(secret: str, code: str, now: float | None = None) -> int | None:
    """The 30-second step a code belongs to, allowing one step of clock drift."""
    totp = pyotp.TOTP(secret)
    current = int((time.time() if now is None else now) // TOTP_STEP_SECONDS)
    for step in (current, current - 1, current + 1):
        if pyotp.utils.strings_equal(totp.at(step * TOTP_STEP_SECONDS), code):
            return step
    return None


def check_code(session: Session, user_id: int, code: str) -> AdminUser | None:
    """Second step. On success the login is complete."""
    user = session.exec(select(AdminUser).where(AdminUser.id == user_id).with_for_update()).first()
    if user is None or _is_locked(user):
        return None
    step = matching_step(crypto.decrypt(user.totp_secret_encrypted), "".join(code.split()))
    if step is None or step <= user.totp_last_step:
        _record_failure(session, user)
        return None
    user.totp_last_step = step
    user.failed_attempts = 0
    user.locked_until = None
    audit.record(session, actor="amit", action="login", entity="admin_user", entity_id=user.id)
    session.commit()
    return user


def log_out(session: Session, user: AdminUser) -> None:
    """Ends every open session, on all devices."""
    user.session_version += 1
    audit.record(session, actor="amit", action="logout", entity="admin_user", entity_id=user.id)
    session.commit()
