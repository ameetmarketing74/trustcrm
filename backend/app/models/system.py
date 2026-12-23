"""The admin login and the audit log."""

from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, CheckConstraint
from sqlmodel import Field

from app.models.base import JSON_OR_NULL, TIMESTAMPTZ, TableBase, utcnow


class AdminUser(TableBase, table=True):
    """Amit's login. The CLI only ever creates one."""

    __tablename__ = "admin_users"
    __table_args__ = (CheckConstraint("email = lower(email)", name="ck_admin_users_email_lower"),)

    email: str = Field(unique=True)
    password_hash: str
    totp_secret_encrypted: str
    # Time step of the last accepted code, so a code works only once.
    totp_last_step: int = Field(default=0, sa_type=BigInteger)
    failed_attempts: int = 0
    locked_until: datetime | None = Field(default=None, sa_type=TIMESTAMPTZ)
    # Goes up on logout or reset, which ends every open session.
    session_version: int = 1


class AuditLog(TableBase, table=True):
    __tablename__ = "audit_log"

    actor: str
    action: str
    entity: str
    entity_id: str | None = None
    before: dict[str, Any] | None = Field(default=None, sa_type=JSON_OR_NULL)
    after: dict[str, Any] | None = Field(default=None, sa_type=JSON_OR_NULL)
    at: datetime = Field(default_factory=utcnow, sa_type=TIMESTAMPTZ, index=True)
