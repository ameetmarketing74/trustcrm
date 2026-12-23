"""The signed session cookie and the CSRF token tied to it.

The cookie holds no secrets: a random id, and after login the user id, the session
version and which login step was reached.
"""

import hashlib
import hmac
import secrets
from dataclasses import asdict, dataclass

from fastapi import Request, Response
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.config import get_settings

COOKIE = "one_crm_session"
SESSION_SECONDS = 12 * 60 * 60
CODE_STEP_SECONDS = 5 * 60


@dataclass(frozen=True)
class CookieSession:
    sid: str
    stage: str = "anonymous"  # anonymous -> password_ok -> logged_in
    user_id: int | None = None
    version: int | None = None


def new_session(
    stage: str = "anonymous", user_id: int | None = None, version: int | None = None
) -> CookieSession:
    return CookieSession(secrets.token_urlsafe(24), stage, user_id, version)


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_settings().session_secret, salt="one-crm-session")


def read(request: Request) -> CookieSession | None:
    raw = request.cookies.get(COOKIE)
    if not raw:
        return None
    try:
        found = CookieSession(**_serializer().loads(raw, max_age=SESSION_SECONDS))
        if found.stage == "password_ok":
            _serializer().loads(raw, max_age=CODE_STEP_SECONDS)
    except (BadSignature, TypeError):
        return None
    return found


def write(response: Response, cookie: CookieSession) -> None:
    response.set_cookie(
        COOKIE,
        _serializer().dumps(asdict(cookie)),
        max_age=SESSION_SECONDS,
        httponly=True,
        secure=get_settings().secure_cookies,
        samesite="lax",
    )


def csrf_token(cookie: CookieSession) -> str:
    key = get_settings().session_secret.encode()
    return hmac.new(key, f"csrf:{cookie.sid}".encode(), hashlib.sha256).hexdigest()


def csrf_ok(cookie: CookieSession | None, token: str) -> bool:
    return cookie is not None and hmac.compare_digest(csrf_token(cookie).encode(), token.encode())
