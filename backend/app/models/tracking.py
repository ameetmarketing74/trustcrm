"""Anonymous visits recorded by the tracking tag."""

from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, ForeignKeyConstraint, Index, UniqueConstraint
from sqlmodel import Field

from app.models.base import JSON_OR_NULL, TIMESTAMPTZ, TableBase, utcnow
from app.models.enums import EVENT_TYPE, SOURCE_PLATFORM, EventType, SourcePlatform


class Visitor(TableBase, table=True):
    """One browser on one site. `visitor_id` is the random id in the oc_v cookie."""

    __tablename__ = "visitors"
    __table_args__ = (
        UniqueConstraint("property_id", "visitor_id", name="uq_visitors_property_visitor"),
    )

    property_id: int = Field(foreign_key="properties.id", sa_type=BigInteger)
    visitor_id: str
    first_touch: dict[str, Any] | None = Field(default=None, sa_type=JSON_OR_NULL)
    last_touch: dict[str, Any] | None = Field(default=None, sa_type=JSON_OR_NULL)
    # Set once they enquire.
    contact_id: int | None = Field(
        default=None, foreign_key="contacts.id", index=True, sa_type=BigInteger
    )


class Event(TableBase, table=True):
    __tablename__ = "events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["property_id", "visitor_id"],
            ["visitors.property_id", "visitors.visitor_id"],
            name="fk_events_visitor",
        ),
        Index("ix_events_property_visitor", "property_id", "visitor_id"),
        Index("ix_events_property_at", "property_id", "at"),
    )

    property_id: int = Field(foreign_key="properties.id", sa_type=BigInteger)
    visitor_id: str
    source_platform: SourcePlatform = Field(sa_type=SOURCE_PLATFORM)
    type: EventType = Field(sa_type=EVENT_TYPE)
    page: str | None = None
    at: datetime = Field(default_factory=utcnow, sa_type=TIMESTAMPTZ)
    # For wa_click: {"ref": "A7K2QX"}, the code added to the WhatsApp message.
    meta: dict[str, Any] | None = Field(default=None, sa_type=JSON_OR_NULL)
