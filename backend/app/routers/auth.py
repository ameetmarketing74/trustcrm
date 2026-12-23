"""Login in two steps, and logout."""

from typing import Annotated

from fastapi import APIRouter, Form, Request, Response
from fastapi.responses import RedirectResponse

from app.db import SessionDep
from app.deps import AdminDep, CsrfDep
from app.services import auth, sessions
from app.templating import templates

router = APIRouter()

LOGIN_ERROR = (
    "That email and password didn't work. After 5 wrong tries, login pauses for 15 minutes."
)
CODE_ERROR = (
    "That code didn't work. Wait for a new code and try again. "
    "After 5 wrong tries, login pauses for 15 minutes."
)


def _page(
    request: Request, name: str, cookie: sessions.CookieSession, error: str = "", **context: str
) -> Response:
    return templates.TemplateResponse(
        request,
        name,
        {"csrf_token": sessions.csrf_token(cookie), "error": error, **context},
        status_code=401 if error else 200,
    )


@router.get("/login")
def login_page(request: Request) -> Response:
    cookie = sessions.read(request)
    if cookie is None or cookie.stage != "anonymous":
        cookie = sessions.new_session()
    response = _page(request, "login.html", cookie)
    sessions.write(response, cookie)
    return response


@router.post("/login", dependencies=[CsrfDep])
def login(
    request: Request,
    session: SessionDep,
    email: Annotated[str, Form(max_length=320)] = "",
    password: Annotated[str, Form(max_length=1024)] = "",
) -> Response:
    user = auth.check_password(session, email, password)
    if user is None:
        cookie = sessions.new_session()
        response = _page(request, "login.html", cookie, LOGIN_ERROR, email=email)
        sessions.write(response, cookie)
        return response
    response = RedirectResponse("/login/code", 303)
    sessions.write(response, sessions.new_session("password_ok", user.id, user.session_version))
    return response


@router.get("/login/code")
def code_page(request: Request) -> Response:
    cookie = sessions.read(request)
    if cookie is None or cookie.stage != "password_ok":
        return RedirectResponse("/login", 303)
    return _page(request, "login_code.html", cookie)


@router.post("/login/code", dependencies=[CsrfDep])
def check_code(
    request: Request,
    session: SessionDep,
    code: Annotated[str, Form(max_length=20)] = "",
) -> Response:
    cookie = sessions.read(request)
    if cookie is None or cookie.stage != "password_ok" or cookie.user_id is None:
        return RedirectResponse("/login", 303)
    user = auth.check_code(session, cookie.user_id, code)
    if user is None:
        # The cookie is left as it was, so the 5-minute limit keeps running.
        return _page(request, "login_code.html", cookie, CODE_ERROR)
    response = RedirectResponse("/leads", 303)
    sessions.write(response, sessions.new_session("logged_in", user.id, user.session_version))
    return response


@router.post("/logout", dependencies=[CsrfDep])
def logout(session: SessionDep, user: AdminDep) -> Response:
    auth.log_out(session, user)
    response = RedirectResponse("/login", 303)
    response.delete_cookie(sessions.COOKIE)
    return response
