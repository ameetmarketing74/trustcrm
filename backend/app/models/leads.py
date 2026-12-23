"""Contacts, leads and the activity timeline."""

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import BigInteger, CheckConstraint, Numeric
from sqlmodel import Field

from app.models.base import JSON_OR_NULL, TIMESTAMPTZ, TableBase, utcnow
from app.models.enums import (
    ACTIVITY_ACTOR,
    ACTIVITY_TYPE,
    SOURCE_PLATFORM,
    ActivityActor,
    ActivityType,
    SourcePlatform,
)


class Contact(TableBase, table=True):
    """A person. Phone and email are each unique, so duplicates merge."""

    __tablename__ = "contacts"
    __table_args__ = (
        CheckConstraint("phone ~ '^\\+[1-9][0-9]{6,14}$'", name="ck_contacts_phone_e164"),
        CheckConstraint("email = lower(email)", name="ck_contacts_email_lower"),
    )

    name: str | None = None
    company: str | None = None
    phone: str | None = Field(default=None, unique=True)
    email: str | None = Field(default=None, unique=True)
    country: str | None = None
    language: str | None = None


class Lead(TableBase, table=True):
    __tablename__ = "leads"
    __table_args__ = (
        CheckConstraint(
            "(value_amount IS NULL) = (value_currency IS NULL)", name="ck_leads_value_pair"
        ),
        CheckConstraint("value_currency ~ '^[A-Z]{3}$'", name="ck_leads_value_currency"),
    )

    contact_id: int = Field(foreign_key="contacts.id", index=True, sa_type=BigInteger)
    # The clean-data rule: both tags are required on every lead.
    property_id: int = Field(foreign_key="properties.id", index=True, sa_type=BigInteger)
    source_platform: SourcePlatform = Field(sa_type=SOURCE_PLATFORM, index=True)
    # Chunk 7 creates `campaigns` and adds the foreign key.
    campaign_id: int | None = Field(default=None, sa_type=BigInteger)
    stage_id: int = Field(foreign_key="pipeline_stages.id", index=True, sa_type=BigInteger)
    service_wanted: str | None = None
    value_amount: Decimal | None = Field(default=None, sa_type=Numeric(12, 2))
    value_currency: str | None = Field(default=None, max_length=3)
    owner: str = "amit"
    first_seen_at: datetime = Field(default_factory=utcnow, sa_type=TIMESTAMPTZ, index=True)
    last_activity_at: datetime = Field(default_factory=utcnow, sa_type=TIMESTAMPTZ)

    utm_source: str | None = None
    utm_medium: str | None = None
    utm_campaign: str | None = None
    utm_content: str | None = None
    utm_term: str | None = None
    gclid: str | None = None
    gbraid: str | None = None
    wbraid: str | None = None
    fbclid: str | None = None

    # WhatsApp ad referral
    ad_id: str | None = None
    ctwa_clid: str | None = None
    headline: str | None = None

    first_touch: dict[str, Any] | None = Field(default=None, sa_type=JSON_OR_NULL)
    last_touch: dict[str, Any] | None = Field(default=None, sa_type=JSON_OR_NULL)
    # Anonymous id from the tracking tag. Chunk 2 creates `visitors`.
    visitor_id: str | None = None
    raw_payload: dict[str, Any] | None = Field(default=None, sa_type=JSON_OR_NULL)


class Activity(TableBase, table=True):
    """One line on a lead's timeline.

    It has its own tags because a message can arrive from a different place than
    the lead did, such as a WhatsApp chat on a lead that began as a site form.
    """

    __tablename__ = "activities"

    lead_id: int = Field(foreign_key="leads.id", index=True, sa_type=BigInteger)
    property_id: int = Field(foreign_key="properties.id", index=True, sa_type=BigInteger)
    source_platform: SourcePlatform = Field(sa_type=SOURCE_PLATFORM)
    type: ActivityType = Field(sa_type=ACTIVITY_TYPE)
    body: str | None = None
    at: datetime = Field(default_factory=utcnow, sa_type=TIMESTAMPTZ)
    by: ActivityActor = Field(sa_type=ACTIVITY_ACTOR)
