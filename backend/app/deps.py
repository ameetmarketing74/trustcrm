"""Checks shared by the admin routes."""

from typing import Annotated

from fastapi import Depends, Form, HTTPException, Request

from app.db import SessionDep
from app.models import AdminUser
from app.services import sessions


class LoginRequired(Exception):
    """Sends the visitor to the login page."""


def require_admin(request: Request, session: SessionDep) -> AdminUser:
    cookie = sessions.read(request)
    if cookie is None or cookie.stage != "logged_in":
        raise LoginRequired
    user = session.get(AdminUser, cookie.user_id)
    if user is None or user.session_version != cookie.version:
        raise LoginRequired
    request.state.csrf_token = sessions.csrf_token(cookie)
    return user


def require_csrf(request: Request, csrf_token: Annotated[str, Form()] = "") -> None:
    if not sessions.csrf_ok(sessions.read(request), csrf_token):
        raise HTTPException(403, "This form has expired. Go back, reload the page and try again.")


AdminDep = Annotated[AdminUser, Depends(require_admin)]
CsrfDep = Depends(require_csrf)
