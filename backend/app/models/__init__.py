"""All tables. Import from here so Alembic sees every one."""

from sqlmodel import SQLModel

from app.models.enums import (
    ActivityActor,
    ActivityType,
    EventType,
    Market,
    PropertyType,
    SourcePlatform,
)
from app.models.imports import ImportFile
from app.models.leads import Activity, Contact, Lead
from app.models.reference import FxRate, PipelineStage, Property, SiteKey
from app.models.system import AdminUser, AuditLog
from app.models.tracking import Event, Visitor

metadata = SQLModel.metadata

__all__ = [
    "Activity",
    "ActivityActor",
    "ActivityType",
    "AdminUser",
    "AuditLog",
    "Contact",
    "Event",
    "EventType",
    "FxRate",
    "ImportFile",
    "Lead",
    "Market",
    "PipelineStage",
    "Property",
    "PropertyType",
    "SiteKey",
    "SourcePlatform",
    "Visitor",
    "metadata",
]
