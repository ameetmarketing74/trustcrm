"""Columns every table shares."""

from datetime import UTC, datetime

from sqlalchemy import BigInteger, DateTime, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel

TIMESTAMPTZ = DateTime(timezone=True)
# Store a missing value as SQL NULL, not as the JSON value null.
JSON_OR_NULL = JSONB(none_as_null=True)


def utcnow() -> datetime:
    return datetime.now(UTC)


class TableBase(SQLModel):
    id: int | None = Field(default=None, primary_key=True, sa_type=BigInteger)
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_type=TIMESTAMPTZ,
        sa_column_kwargs={"server_default": func.now()},
    )
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=TIMESTAMPTZ,
        sa_column_kwargs={"server_default": func.now(), "onupdate": utcnow},
    )
