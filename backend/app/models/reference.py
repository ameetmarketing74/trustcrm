"""Properties, site keys, pipeline stages and exchange rates."""

from datetime import date
from decimal import Decimal

from sqlalchemy import BigInteger, CheckConstraint, Column, Numeric, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY
from sqlmodel import Field

from app.models.base import TableBase
from app.models.enums import MARKET, PROPERTY_TYPE, Market, PropertyType


class Property(TableBase, table=True):
    """One site, app or offer that leads are for."""

    __tablename__ = "properties"
    __table_args__ = (CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_properties_currency"),)

    name: str
    slug: str = Field(unique=True)
    type: PropertyType = Field(sa_type=PROPERTY_TYPE)
    domain_or_package: str | None = None
    market: Market = Field(sa_type=MARKET)
    currency: str = Field(max_length=3)
    active: bool = True


class SiteKey(TableBase, table=True):
    """Public key a site or app sends with its leads (used from chunk 2)."""

    __tablename__ = "site_keys"

    property_id: int = Field(foreign_key="properties.id", index=True, sa_type=BigInteger)
    public_key: str = Field(unique=True)
    allowed_origins: list[str] = Field(
        default_factory=list,
        sa_column=Column(ARRAY(String), nullable=False, server_default="{}"),
    )
    active: bool = True


class PipelineStage(TableBase, table=True):
    __tablename__ = "pipeline_stages"

    name: str = Field(unique=True)
    position: int


class FxRate(TableBase, table=True):
    """Value of one unit of `currency` in INR on `date`."""

    __tablename__ = "fx_rates"
    __table_args__ = (
        UniqueConstraint("date", "currency", name="uq_fx_rates_date_currency"),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_fx_rates_currency"),
        CheckConstraint("rate_to_inr > 0", name="ck_fx_rates_rate"),
    )

    date: date
    currency: str = Field(max_length=3)
    rate_to_inr: Decimal = Field(sa_type=Numeric(18, 8))
