"""Saves enquiries and visits sent by the sites."""

import re
from datetime import timedelta
from typing import Any

from sqlalchemy import func, text
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import Session, select, update

from app.models import (
    Activity,
    ActivityActor,
    ActivityType,
    Event,
    EventType,
    Lead,
    PipelineStage,
    Property,
    Visitor,
)
from app.models.base import utcnow
from app.services import contacts
from app.services.attribution import clean_text, clean_touch, detect_source, tags_from

REPEAT_WINDOW = timedelta(days=7)
CLOSED_STAGES = ("Won", "Lost")
HONEYPOT = "hp_url"
VISITOR_ID = re.compile(r"[A-Za-z0-9-]{8,64}")
REF_CODE = re.compile(r"[A-Z0-9]{4,10}")
_INTAKE_LOCK = 72_001  # Any fixed number: names the Postgres advisory lock below.


class InvalidPayload(ValueError):
    """The message is safe to show to whoever is wiring up a form."""


def lock_intake(session: Session) -> None:
    """Held until the transaction ends."""
    session.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": _INTAKE_LOCK})


def clean_visitor_id(value: Any) -> str | None:
    return value if isinstance(value, str) and VISITOR_ID.fullmatch(value) else None


def _page(value: Any) -> str | None:
    """Without the query string, which can hold personal details."""
    found = clean_text(value, 2000)
    return re.split(r"[?#]", found)[0][:500] or None if found else None


def save_lead(session: Session, site: Property, payload: dict[str, Any]) -> None:
    raw_phone = clean_text(payload.get("phone"), 100)
    raw_email = clean_text(payload.get("email"), 320)
    if not raw_phone and not raw_email:
        raise InvalidPayload("Send a phone or an email.")

    phone = contacts.clean_phone(raw_phone, site.market)
    email = contacts.clean_email(raw_email)
    first_touch = clean_touch(payload.get("first_touch"))
    last_touch = clean_touch(payload.get("last_touch"))
    tags = tags_from(payload, last_touch)
    source = detect_source(tags)
    service = clean_text(payload.get("service"), 200)
    visitor_id = clean_visitor_id(payload.get("visitor_id"))
    now = utcnow()

    # One enquiry at a time, so a double click can't create the same person twice.
    lock_intake(session)
    contact = contacts.find_or_create(
        session,
        phone=phone,
        email=email,
        name=clean_text(payload.get("name"), 200),
        company=clean_text(payload.get("company"), 200),
    )
    lead = session.exec(
        select(Lead)
        .join(PipelineStage)
        .where(
            Lead.contact_id == contact.id,
            Lead.property_id == site.id,
            Lead.last_activity_at >= now - REPEAT_WINDOW,
            PipelineStage.name.not_in(CLOSED_STAGES),
        )
        .order_by(Lead.last_activity_at.desc())
    ).first()
    if lead is None:
        first_stage = session.exec(select(PipelineStage).order_by(PipelineStage.position)).first()
        lead = Lead(
            contact_id=contact.id,
            property_id=site.id,
            source_platform=source,
            stage_id=first_stage.id,
            service_wanted=service,
            first_seen_at=now,
            last_activity_at=now,
            first_touch=first_touch,
            last_touch=last_touch,
            visitor_id=visitor_id,
            raw_payload=payload,
            **tags,
        )
        session.add(lead)
        session.flush()
    else:
        lead.last_activity_at = now
        lead.last_touch = last_touch or lead.last_touch

    # Details we couldn't read as a phone or email are kept in the note, as typed.
    lines = [
        clean_text(payload.get("message"), 5000),
        f"Service: {service}" if service else None,
        f"Phone as typed: {raw_phone}" if raw_phone and not phone else None,
        f"Email as typed: {raw_email}" if raw_email and not email else None,
        f"Page: {page}" if (page := _page(payload.get("page_url"))) else None,
    ]
    session.add(
        Activity(
            lead_id=lead.id,
            property_id=site.id,
            source_platform=source,
            type=ActivityType.FORM,
            body="\n".join(line for line in lines if line) or None,
            at=now,
            by=ActivityActor.SYSTEM,
        )
    )
    if visitor_id:
        session.exec(
            update(Visitor)
            .where(Visitor.property_id == site.id, Visitor.visitor_id == visitor_id)
            .values(contact_id=contact.id)
        )
    session.commit()


def save_event(session: Session, site: Property, payload: dict[str, Any]) -> None:
    visitor_id = clean_visitor_id(payload.get("visitor_id"))
    if visitor_id is None:
        raise InvalidPayload("visitor_id is missing or not valid.")
    if payload.get("type") not in list(EventType):
        raise InvalidPayload("type must be one of: " + ", ".join(EventType))
    kind = EventType(payload["type"])
    meta = None
    if kind is EventType.WA_CLICK:
        ref = payload.get("ref")
        if not isinstance(ref, str) or not REF_CODE.fullmatch(ref):
            raise InvalidPayload("ref is missing or not valid.")
        meta = {"ref": ref}

    last_touch = clean_touch(payload.get("last_touch"))
    row = insert(Visitor).values(
        property_id=site.id,
        visitor_id=visitor_id,
        first_touch=clean_touch(payload.get("first_touch")) or last_touch,
        last_touch=last_touch,
    )
    # The first touch is never overwritten.
    session.execute(
        row.on_conflict_do_update(
            constraint="uq_visitors_property_visitor",
            set_={
                "last_touch": func.coalesce(row.excluded.last_touch, Visitor.last_touch),
                "updated_at": func.now(),
            },
        )
    )
    session.add(
        Event(
            property_id=site.id,
            visitor_id=visitor_id,
            source_platform=detect_source(last_touch or {}),
            type=kind,
            page=_page(payload.get("page")),
            meta=meta,
        )
    )
    session.commit()
