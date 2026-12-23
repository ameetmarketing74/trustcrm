"""The three filters every page shares: source, site or app, dates."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlmodel import Session, func, select

from app.models import Contact, Lead, PipelineStage, Property, SourcePlatform

DATE_RANGES = {
    "": "Any time",
    "today": "Today",
    "7d": "Last 7 days",
    "30d": "Last 30 days",
    "month": "This month",
}


@dataclass(frozen=True)
class Filters:
    source: SourcePlatform | None = None
    property_id: int | None = None
    dates: str = ""

    @classmethod
    def parse(cls, source: str, property_id: str, dates: str) -> "Filters":
        """Values that aren't on a fixed list count as "all"."""
        return cls(
            source=SourcePlatform(source) if source in set(SourcePlatform) else None,
            # Up to 18 digits always fits a Postgres bigint.
            property_id=int(property_id)
            if property_id.isascii() and property_id.isdigit() and len(property_id) <= 18
            else None,
            dates=dates if dates in DATE_RANGES else "",
        )

    @property
    def active(self) -> bool:
        return bool(self.source or self.property_id is not None or self.dates)

    def since(self, now: datetime, tz: ZoneInfo) -> datetime | None:
        """Start of the range, at midnight in Amit's time zone."""
        midnight = now.astimezone(tz).replace(hour=0, minute=0, second=0, microsecond=0)
        return {
            "today": midnight,
            "7d": midnight - timedelta(days=6),
            "30d": midnight - timedelta(days=29),
            "month": midnight.replace(day=1),
        }.get(self.dates)


def _matching(query, filters: Filters, now: datetime, tz: ZoneInfo):
    if filters.source:
        query = query.where(Lead.source_platform == filters.source)
    if filters.property_id is not None:
        query = query.where(Lead.property_id == filters.property_id)
    if since := filters.since(now, tz):
        query = query.where(Lead.first_seen_at >= since)
    return query


def count_leads(session: Session, filters: Filters, now: datetime, tz: ZoneInfo) -> int:
    query = select(func.count()).select_from(Lead)
    return session.exec(_matching(query, filters, now, tz)).one()


def latest_leads(
    session: Session, filters: Filters, now: datetime, tz: ZoneInfo, limit: int
) -> list[tuple[Lead, Contact, Property, PipelineStage]]:
    query = (
        select(Lead, Contact, Property, PipelineStage)
        .join(Contact, Contact.id == Lead.contact_id)
        .join(Property, Property.id == Lead.property_id)
        .join(PipelineStage, PipelineStage.id == Lead.stage_id)
        .order_by(Lead.first_seen_at.desc(), Lead.id.desc())
        .limit(limit)
    )
    return list(session.exec(_matching(query, filters, now, tz)).all())


def active_properties(session: Session) -> list[Property]:
    return list(session.exec(select(Property).where(Property.active).order_by(Property.name)).all())
