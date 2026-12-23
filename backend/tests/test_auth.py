from datetime import timedelta

import pyotp
import pytest
from sqlmodel import select

from app.config import get_settings
from app.models import AuditLog
from app.models.base import utcnow
from app.services import auth, sessions
from tests.conftest import EMAIL, PASSWORD, TOTP_SECRET, csrf_from


def current_code() -> str:
    return pyotp.TOTP(TOTP_SECRET).now()


def post_password(client, password=PASSWORD, email=EMAIL):
    token = csrf_from(client.get("/login").text)
    return client.post(
        "/login", data={"csrf_token": token, "email": email, "password": password}
    )


def post_code(client, code):
    token = csrf_from(client.get("/login/code").text)
    return client.post("/login/code", data={"csrf_token": token, "code": code})


def log_in(client):
    assert post_password(client).headers["location"] == "/login/code"
    response = post_code(client, current_code())
    assert response.headers["location"] == "/leads"
    return response


def test_amit_logs_in_and_sees_an_empty_inbox(client, admin):
    log_in(client)
    page = client.get("/leads")
    assert page.status_code == 200
    assert "No leads yet" in page.text


@pytest.mark.parametrize("path", ["/", "/leads", "/settings"])
def test_pages_need_a_login(client, admin, path):
    response = client.get(path)
    assert (response.status_code, response.headers["location"]) == (303, "/login")


def test_password_alone_is_not_enough(client, admin):
    post_password(client)
    assert client.get("/leads").headers["location"] == "/login"


def test_email_case_and_spaces_do_not_matter(client, admin):
    assert post_password(client, email=f" {EMAIL.upper()} ").status_code == 303


def test_wrong_password_and_unknown_email_look_the_same(client, admin):
    wrong = post_password(client, password="nope")
    unknown = post_password(client, email="other@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert auth.MAX_FAILURES == 5 and "After 5 wrong tries" in wrong.text
    assert "After 5 wrong tries" in unknown.text


def test_five_wrong_passwords_lock_even_the_right_one(client, admin, session):
    for _ in range(auth.MAX_FAILURES):
        post_password(client, password="nope")
    assert post_password(client).status_code == 401
    assert session.exec(select(AuditLog.action)).all() == ["login_locked"]

    session.refresh(admin)
    admin.locked_until = utcnow() - timedelta(seconds=1)
    session.commit()
    log_in(client)


def test_repeating_the_password_does_not_reset_the_code_limit(client, admin):
    for _ in range(auth.MAX_FAILURES):
        post_password(client)
        assert post_code(client, "abcdef").status_code == 401
    assert post_password(client).status_code == 401


def test_a_code_works_only_once(client, admin):
    log_in(client)
    client.cookies.clear()
    post_password(client)
    # The same code again, still inside its time window.
    assert post_code(client, current_code()).status_code == 401


def test_code_step_expires_after_five_minutes(client, admin, monkeypatch):
    post_password(client)
    monkeypatch.setattr(sessions, "CODE_STEP_SECONDS", -1)
    assert client.get("/login/code").headers["location"] == "/login"


def test_code_allows_one_step_of_clock_drift():
    now = 1_800_000_000
    totp = pyotp.TOTP(TOTP_SECRET)
    assert auth.matching_step(TOTP_SECRET, totp.at(now - 30), now) == now // 30 - 1
    assert auth.matching_step(TOTP_SECRET, totp.at(now - 90), now) is None


@pytest.mark.parametrize("path", ["/login", "/login/code", "/logout"])
def test_forms_need_a_csrf_token(client, admin, path):
    client.get("/login")
    assert client.post(path, data={"email": EMAIL, "password": PASSWORD}).status_code == 403


def test_csrf_token_from_another_session_is_refused(client, admin):
    stolen = csrf_from(client.get("/login").text)
    client.cookies.clear()
    client.get("/login")
    data = {"csrf_token": stolen, "email": EMAIL, "password": PASSWORD}
    assert client.post("/login", data=data).status_code == 403


def test_logout_ends_the_session_even_for_a_copied_cookie(client, admin, session):
    log_in(client)
    copied = client.cookies[sessions.COOKIE]
    token = csrf_from(client.get("/leads").text)
    assert client.post("/logout", data={"csrf_token": token}).headers["location"] == "/login"

    client.cookies.clear()
    client.cookies.set(sessions.COOKIE, copied)
    assert client.get("/leads").headers["location"] == "/login"
    assert session.exec(select(AuditLog.action).order_by(AuditLog.id)).all() == ["login", "logout"]


def test_tampered_cookie_is_refused(client, admin):
    log_in(client)
    value = client.cookies[sessions.COOKIE]
    client.cookies.clear()
    client.cookies.set(sessions.COOKIE, "x" + value)
    assert client.get("/leads").headers["location"] == "/login"


def test_session_cookie_flags(client, admin, monkeypatch):
    header = client.get("/login").headers["set-cookie"]
    assert "HttpOnly" in header and "SameSite=lax" in header and "Secure" not in header

    monkeypatch.setattr(get_settings(), "app_base_url", "https://crm.example.com")
    client.cookies.clear()
    assert "Secure" in client.get("/login").headers["set-cookie"]


def test_authenticator_secret_is_encrypted(admin):
    assert TOTP_SECRET not in admin.totp_secret_encrypted
