"""Clean phones and emails, and one contact per person."""

import re

import phonenumbers
from sqlmodel import Session, select

from app.models import Contact, Market

REGIONS = {Market.IN: "IN", Market.AE: "AE", Market.UK: "GB", Market.US: "US"}
E164 = re.compile(r"\+[1-9][0-9]{6,14}")
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def clean_phone(text: str | None, market: Market) -> str | None:
    """E.164, reading local numbers as belonging to the site's market."""
    if not text:
        return None
    try:
        number = phonenumbers.parse(text, REGIONS.get(market))
    except phonenumbers.NumberParseException:
        return None
    if not phonenumbers.is_possible_number(number):
        return None
    result = phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)
    return result if E164.fullmatch(result) else None


def first_phone(text: str | None, market: Market) -> str | None:
    """The first number in a messy cell, such as "+971 50 123 4567 (also 04 123 4567)"."""
    if not text:
        return None
    found = phonenumbers.PhoneNumberMatcher(
        text, REGIONS.get(market), leniency=phonenumbers.Leniency.POSSIBLE
    )
    for match in found:
        if phone := clean_phone(match.raw_string, market):
            return phone
    return None


def first_email(text: str | None) -> str | None:
    found = re.search(r"[^\s@,;:<>()]+@[^\s@,;:<>()]+\.[^\s@,;:<>()]+", text or "")
    return clean_email(found[0].rstrip(".")) if found else None


def clean_email(text: str | None) -> str | None:
    return text.lower() if text and EMAIL.fullmatch(text) else None


def find_or_create(
    session: Session, *, phone: str | None, email: str | None, **details: str | None
) -> Contact:
    """Match by phone, then email. Only fills gaps: a form never overwrites saved details."""
    by_phone = by_email = None
    if phone:
        by_phone = session.exec(select(Contact).where(Contact.phone == phone)).first()
    if email:
        by_email = session.exec(select(Contact).where(Contact.email == email)).first()
    contact = by_phone or by_email
    if contact is None:
        contact = Contact(phone=phone, email=email, **details)
        session.add(contact)
    else:
        if contact.phone is None and by_phone is None:
            contact.phone = phone
        if contact.email is None and by_email is None:
            contact.email = email
        for name, value in details.items():
            if getattr(contact, name) is None:
                setattr(contact, name, value)
    session.flush()
    return contact
