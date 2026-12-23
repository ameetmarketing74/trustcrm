"""All tables. Import from here so Alembic sees every one."""

from sqlmodel import SQLModel

from app.models.enums import ActivityActor, ActivityType, Market, PropertyType, SourcePlatform
from app.models.leads import Activity, Contact, Lead
from app.models.reference import FxRate, PipelineStage, Property, SiteKey
from app.models.system import AdminUser, AuditLog

metadata = SQLModel.metadata

__all__ = [
    "Activity",
    "ActivityActor",
    "ActivityType",
    "AdminUser",
    "AuditLog",
    "Contact",
    "FxRate",
    "Lead",
    "Market",
    "PipelineStage",
    "Property",
    "PropertyType",
    "SiteKey",
    "SourcePlatform",
    "metadata",
]
