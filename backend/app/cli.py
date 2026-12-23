"""Set up the one admin login. Run from backend/:

python -m app.cli create-admin
python -m app.cli reset-admin     (forgotten password, lost phone, or locked out)
"""

import argparse
import getpass
import sys

import pyotp
from sqlmodel import Session, select

from app.db import get_engine
from app.models import AdminUser
from app.services import audit, auth, crypto


def _ask_password() -> str:
    while True:
        password = getpass.getpass(f"New password ({auth.MIN_PASSWORD_LENGTH}+ characters): ")
        if len(password) < auth.MIN_PASSWORD_LENGTH:
            print("Too short.")
        elif password != getpass.getpass("Same password again: "):
            print("Those didn't match.")
        else:
            return password


def _set_up_authenticator(email: str) -> tuple[str, int]:
    """Shows a new secret and waits for a correct code, so a typo can't lock Amit out."""
    secret = pyotp.random_base32()
    print("\nIn your authenticator app, add an account by 'setup key' (time based):")
    print("  Account: One CRM")
    print(f"  Key:     {secret}")
    print(f"  Or link: {pyotp.TOTP(secret).provisioning_uri(email, issuer_name='One CRM')}\n")
    while True:
        step = auth.matching_step(secret, "".join(input("Code from the app: ").split()))
        if step is not None:
            return secret, step
        print("That code doesn't match. Try the next one.")


def create_admin(session: Session) -> int:
    if session.exec(select(AdminUser)).first():
        print("The admin login already exists. To change it, use reset-admin.")
        return 1
    email = input("Email: ").strip().lower()
    if "@" not in email:
        print("That isn't an email address.")
        return 1
    password = _ask_password()
    secret, step = _set_up_authenticator(email)
    user = AdminUser(
        email=email,
        password_hash=auth.hash_password(password),
        totp_secret_encrypted=crypto.encrypt(secret),
        totp_last_step=step,
    )
    session.add(user)
    session.flush()
    audit.record(
        session, actor="cli", action="admin_created", entity="admin_user", entity_id=user.id
    )
    session.commit()
    print("Done. Log in with the next code your app shows.")
    return 0


def reset_admin(session: Session) -> int:
    user = session.exec(select(AdminUser)).first()
    if user is None:
        print("There is no admin login yet. Use create-admin.")
        return 1
    print(f"Resetting the login for {user.email}.")
    password = _ask_password()
    secret, step = _set_up_authenticator(user.email)
    user.password_hash = auth.hash_password(password)
    user.totp_secret_encrypted = crypto.encrypt(secret)
    user.totp_last_step = step
    user.failed_attempts = 0
    user.locked_until = None
    user.session_version += 1
    audit.record(session, actor="cli", action="admin_reset", entity="admin_user", entity_id=user.id)
    session.commit()
    print("Done. Every open session is logged out.")
    return 0


COMMANDS = {"create-admin": create_admin, "reset-admin": reset_admin}


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    parser.add_argument("command", choices=COMMANDS)
    with Session(get_engine()) as session:
        return COMMANDS[parser.parse_args().command](session)


if __name__ == "__main__":
    sys.exit(main())
