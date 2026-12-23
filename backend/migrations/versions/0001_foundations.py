"""foundations

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
import sqlmodel
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# Declared once because `source_platform` is used by more than one table.
PROPERTY_TYPE = postgresql.ENUM(
    "website",
    "app",
    "offer",
    name="property_type",
    create_type=False,
)
MARKET = postgresql.ENUM(
    "IN",
    "AE",
    "UK",
    "US",
    "other",
    name="market",
    create_type=False,
)
SOURCE_PLATFORM = postgresql.ENUM(
    "website_form",
    "whatsapp",
    "meta_ads",
    "google_ads",
    "google_search",
    "play_store",
    "admob",
    "adsense",
    "email",
    "manual_import",
    name="source_platform",
    create_type=False,
)
ACTIVITY_TYPE = postgresql.ENUM(
    "form",
    "wa_in",
    "wa_out",
    "email",
    "call",
    "note",
    "stage_change",
    name="activity_type",
    create_type=False,
)
ACTIVITY_ACTOR = postgresql.ENUM(
    "bot",
    "amit",
    "system",
    name="activity_actor",
    create_type=False,
)
ENUMS = [PROPERTY_TYPE, MARKET, SOURCE_PLATFORM, ACTIVITY_TYPE, ACTIVITY_ACTOR]

STAGES = ["New", "Contacted", "Replied", "Demo", "Proposal", "Won", "Lost"]


def upgrade() -> None:
    for enum in ENUMS:
        enum.create(op.get_bind())
    op.create_table(
        "admin_users",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("email", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("password_hash", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("totp_secret_encrypted", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("totp_last_step", sa.BigInteger(), nullable=False),
        sa.Column("failed_attempts", sa.Integer(), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("session_version", sa.Integer(), nullable=False),
        sa.CheckConstraint("email = lower(email)", name="ck_admin_users_email_lower"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_table(
        "audit_log",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("actor", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("action", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("entity", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("entity_id", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column(
            "before", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True
        ),
        sa.Column(
            "after", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True
        ),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_audit_log_at"), "audit_log", ["at"], unique=False)
    op.create_table(
        "contacts",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("company", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("phone", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("email", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("country", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("language", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.CheckConstraint("phone ~ '^\\+[1-9][0-9]{6,14}$'", name="ck_contacts_phone_e164"),
        sa.CheckConstraint("email = lower(email)", name="ck_contacts_email_lower"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
        sa.UniqueConstraint("phone"),
    )
    op.create_table(
        "fx_rates",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("currency", sqlmodel.sql.sqltypes.AutoString(length=3), nullable=False),
        sa.Column("rate_to_inr", sa.Numeric(precision=18, scale=8), nullable=False),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_fx_rates_currency"),
        sa.CheckConstraint("rate_to_inr > 0", name="ck_fx_rates_rate"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("date", "currency", name="uq_fx_rates_date_currency"),
    )
    op.create_table(
        "pipeline_stages",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "properties",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("slug", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("type", PROPERTY_TYPE, nullable=False),
        sa.Column("domain_or_package", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("market", MARKET, nullable=False),
        sa.Column("currency", sqlmodel.sql.sqltypes.AutoString(length=3), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_properties_currency"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_table(
        "leads",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("contact_id", sa.BigInteger(), nullable=False),
        sa.Column("property_id", sa.BigInteger(), nullable=False),
        sa.Column("source_platform", SOURCE_PLATFORM, nullable=False),
        sa.Column("campaign_id", sa.BigInteger(), nullable=True),
        sa.Column("stage_id", sa.BigInteger(), nullable=False),
        sa.Column("service_wanted", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("value_amount", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("value_currency", sqlmodel.sql.sqltypes.AutoString(length=3), nullable=True),
        sa.Column("owner", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("utm_source", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("utm_medium", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("utm_campaign", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("utm_content", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("utm_term", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("gclid", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("gbraid", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("wbraid", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("fbclid", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("ad_id", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("ctwa_clid", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("headline", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column(
            "first_touch", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True
        ),
        sa.Column(
            "last_touch", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True
        ),
        sa.Column("visitor_id", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column(
            "raw_payload", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True
        ),
        sa.CheckConstraint("value_currency ~ '^[A-Z]{3}$'", name="ck_leads_value_currency"),
        sa.CheckConstraint(
            "(value_amount IS NULL) = (value_currency IS NULL)", name="ck_leads_value_pair"
        ),
        sa.ForeignKeyConstraint(
            ["contact_id"],
            ["contacts.id"],
        ),
        sa.ForeignKeyConstraint(
            ["property_id"],
            ["properties.id"],
        ),
        sa.ForeignKeyConstraint(
            ["stage_id"],
            ["pipeline_stages.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_leads_contact_id"), "leads", ["contact_id"], unique=False)
    op.create_index(op.f("ix_leads_first_seen_at"), "leads", ["first_seen_at"], unique=False)
    op.create_index(op.f("ix_leads_property_id"), "leads", ["property_id"], unique=False)
    op.create_index(op.f("ix_leads_source_platform"), "leads", ["source_platform"], unique=False)
    op.create_index(op.f("ix_leads_stage_id"), "leads", ["stage_id"], unique=False)
    op.create_table(
        "site_keys",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("property_id", sa.BigInteger(), nullable=False),
        sa.Column("public_key", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column(
            "allowed_origins", postgresql.ARRAY(sa.String()), server_default="{}", nullable=False
        ),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["property_id"],
            ["properties.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("public_key"),
    )
    op.create_index(op.f("ix_site_keys_property_id"), "site_keys", ["property_id"], unique=False)
    op.create_table(
        "activities",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("lead_id", sa.BigInteger(), nullable=False),
        sa.Column("property_id", sa.BigInteger(), nullable=False),
        sa.Column("source_platform", SOURCE_PLATFORM, nullable=False),
        sa.Column("type", ACTIVITY_TYPE, nullable=False),
        sa.Column("body", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("by", ACTIVITY_ACTOR, nullable=False),
        sa.ForeignKeyConstraint(
            ["lead_id"],
            ["leads.id"],
        ),
        sa.ForeignKeyConstraint(
            ["property_id"],
            ["properties.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_activities_lead_id"), "activities", ["lead_id"], unique=False)
    op.create_index(op.f("ix_activities_property_id"), "activities", ["property_id"], unique=False)
    op.bulk_insert(
        sa.table(
            "pipeline_stages", sa.column("name", sa.String), sa.column("position", sa.Integer)
        ),
        [{"name": name, "position": position} for position, name in enumerate(STAGES, start=1)],
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_activities_property_id"), table_name="activities")
    op.drop_index(op.f("ix_activities_lead_id"), table_name="activities")
    op.drop_table("activities")
    op.drop_index(op.f("ix_site_keys_property_id"), table_name="site_keys")
    op.drop_table("site_keys")
    op.drop_index(op.f("ix_leads_stage_id"), table_name="leads")
    op.drop_index(op.f("ix_leads_source_platform"), table_name="leads")
    op.drop_index(op.f("ix_leads_property_id"), table_name="leads")
    op.drop_index(op.f("ix_leads_first_seen_at"), table_name="leads")
    op.drop_index(op.f("ix_leads_contact_id"), table_name="leads")
    op.drop_table("leads")
    op.drop_table("properties")
    op.drop_table("pipeline_stages")
    op.drop_table("fx_rates")
    op.drop_table("contacts")
    op.drop_index(op.f("ix_audit_log_at"), table_name="audit_log")
    op.drop_table("audit_log")
    op.drop_table("admin_users")
    for enum in reversed(ENUMS):
        enum.drop(op.get_bind())
