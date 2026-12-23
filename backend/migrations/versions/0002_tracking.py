"""tracking

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
import sqlmodel
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# Created by 0001.
SOURCE_PLATFORM = postgresql.ENUM(name="source_platform", create_type=False)
EVENT_TYPE = postgresql.ENUM(
    "page_view", "app_open", "form_submit", "wa_click", name="event_type", create_type=False
)


def upgrade() -> None:
    EVENT_TYPE.create(op.get_bind())
    op.create_table(
        "visitors",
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
        sa.Column("visitor_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column(
            "first_touch", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True
        ),
        sa.Column(
            "last_touch", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True
        ),
        sa.Column("contact_id", sa.BigInteger(), nullable=True),
        sa.ForeignKeyConstraint(
            ["contact_id"],
            ["contacts.id"],
        ),
        sa.ForeignKeyConstraint(
            ["property_id"],
            ["properties.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("property_id", "visitor_id", name="uq_visitors_property_visitor"),
    )
    op.create_index(op.f("ix_visitors_contact_id"), "visitors", ["contact_id"], unique=False)
    op.create_table(
        "events",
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
        sa.Column("visitor_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("source_platform", SOURCE_PLATFORM, nullable=False),
        sa.Column("type", EVENT_TYPE, nullable=False),
        sa.Column("page", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "meta", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True
        ),
        sa.ForeignKeyConstraint(
            ["property_id", "visitor_id"],
            ["visitors.property_id", "visitors.visitor_id"],
            name="fk_events_visitor",
        ),
        sa.ForeignKeyConstraint(
            ["property_id"],
            ["properties.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_events_property_at", "events", ["property_id", "at"], unique=False)
    op.create_index(
        "ix_events_property_visitor", "events", ["property_id", "visitor_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_events_property_visitor", table_name="events")
    op.drop_index("ix_events_property_at", table_name="events")
    op.drop_table("events")
    op.drop_index(op.f("ix_visitors_contact_id"), table_name="visitors")
    op.drop_table("visitors")
    EVENT_TYPE.drop(op.get_bind())
