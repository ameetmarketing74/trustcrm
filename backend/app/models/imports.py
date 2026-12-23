"""One row per uploaded file: a draft while it is being checked, then the log of what it did."""

from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger
from sqlmodel import Field

from app.models.base import JSON_OR_NULL, TIMESTAMPTZ, TableBase
from app.models.enums import MARKET, SOURCE_PLATFORM, Market, SourcePlatform


class ImportFile(TableBase, table=True):
    __tablename__ = "import_files"

    filename: str
    property_id: int = Field(foreign_key="properties.id", index=True, sa_type=BigInteger)
    source_platform: SourcePlatform = Field(
        default=SourcePlatform.MANUAL_IMPORT, sa_type=SOURCE_PLATFORM
    )
    # Which country phone numbers without a country code belong to.
    market: Market = Field(sa_type=MARKET)
    headers: list[str] = Field(sa_type=JSON_OR_NULL)
    # Emptied once imported, so people's details aren't kept twice.
    rows: list[list[str]] | None = Field(default=None, sa_type=JSON_OR_NULL)
    # {"fields": {"email": 8, ...}, "channel": "whatsapp"}: column numbers from 0.
    mapping: dict[str, Any] | None = Field(default=None, sa_type=JSON_OR_NULL)
    imported_at: datetime | None = Field(default=None, sa_type=TIMESTAMPTZ)
    new_leads: int = 0
    matched_leads: int = 0
    skipped_rows: int = 0
