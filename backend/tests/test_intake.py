import json
import re

import pytest
from sqlmodel import select

from app.models import (
    Activity,
    Contact,
    Event,
    Lead,
    Market,
    PipelineStage,
    Property,
    PropertyType,
    SiteKey,
    SourcePlatform,
    Visitor,
)
from app.routers import public_api
from app.services.attribution import detect_source
from app.services.contacts import clean_phone
from app.services.rate_limit import client_ip, limiter

ORIGIN = "https://example.com"
KEY = "example-com_0123456789abcdef"
VISITOR = "abcdefgh12345678"
ADS = {"gclid": "click-1", "utm_source": "google", "utm_campaign": "spring", "at": "2026-01-01"}


@pytest.fixture(autouse=True)
def fresh_limits():
    limiter._counts.clear()


@pytest.fixture
def site(session) -> Property:
    row = Property(
        name="example.com",
        slug="example-com",
        type=PropertyType.WEBSITE,
        domain_or_package="example.com",
        market=Market.AE,
        currency="AED",
    )
    session.add(row)
    session.flush()
    session.add(SiteKey(property_id=row.id, public_key=KEY, allowed_origins=[ORIGIN]))
    session.commit()
    return row


def send(client, path="leads", origin=ORIGIN, key=KEY, **payload):
    """The way the tag sends it: JSON as plain text, with the key in the body."""
    headers = {"Origin": origin, "Content-Type": "text/plain"}
    body = json.dumps({"site_key": key, **payload})
    return client.post(f"/api/v1/{path}", content=body, headers=headers)


def rows(session, table):
    session.expire_all()
    return session.exec(select(table).order_by(table.id)).all()


def test_form_creates_a_tagged_lead(client, session, site):
    response = send(
        client,
        name="Test Person",
        phone="050 123 4567",
        email="Person@Example.com",
        message="Hello",
        utm_source="newsletter",
        page_url="https://example.com/contact?email=private",
    )
    assert (response.status_code, response.json()) == (201, {"ok": True})
    assert response.headers["access-control-allow-origin"] == ORIGIN

    [lead] = rows(session, Lead)
    assert lead.property_id == site.id
    assert lead.source_platform == SourcePlatform.WEBSITE_FORM
    assert lead.utm_source == "newsletter"
    assert session.get(PipelineStage, lead.stage_id).name == "New"
    assert "site_key" not in lead.raw_payload
    [contact] = rows(session, Contact)
    assert (contact.phone, contact.email) == ("+971501234567", "person@example.com")
    [activity] = rows(session, Activity)
    assert activity.body == "Hello\nPage: https://example.com/contact"


def test_key_can_come_in_the_header(client, session, site):
    headers = {"Origin": ORIGIN, "X-Site-Key": KEY}
    response = client.post("/api/v1/leads", json={"email": "a@example.com"}, headers=headers)
    assert response.status_code == 201


@pytest.mark.parametrize(
    "change", [{"key": "wrong"}, {"key": None}, {"key": ["x"]}, {"origin": "https://evil.example"}]
)
def test_wrong_key_or_address_is_refused(client, session, site, change):
    response = send(client, email="a@example.com", **change)
    assert response.status_code == 403
    assert "access-control-allow-origin" not in response.headers
    assert rows(session, Lead) == []


@pytest.mark.parametrize("switched_off", [SiteKey, Property])
def test_revoked_key_or_switched_off_site_is_refused(client, session, site, switched_off):
    rows(session, switched_off)[0].active = False
    session.commit()
    assert send(client, email="a@example.com").status_code == 403


def test_preflight(client, site):
    ok = client.options("/api/v1/leads", headers={"Origin": ORIGIN})
    assert ok.status_code == 204
    assert ok.headers["access-control-allow-origin"] == ORIGIN
    assert "X-Site-Key" in ok.headers["access-control-allow-headers"]
    assert (
        client.options("/api/v1/leads", headers={"Origin": "https://x.example"}).status_code == 403
    )


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        ({}, SourcePlatform.WEBSITE_FORM),
        ({"utm_source": "newsletter"}, SourcePlatform.WEBSITE_FORM),
        ({"gclid": "1"}, SourcePlatform.GOOGLE_ADS),
        ({"gbraid": "1"}, SourcePlatform.GOOGLE_ADS),
        ({"wbraid": "1"}, SourcePlatform.GOOGLE_ADS),
        ({"fbclid": "1"}, SourcePlatform.META_ADS),
        ({"utm_source": "Facebook"}, SourcePlatform.META_ADS),
        ({"utm_source": "instagram"}, SourcePlatform.META_ADS),
    ],
)
def test_source_detection(tags, expected):
    assert detect_source(tags) == expected


def test_tags_fall_back_to_the_last_touch(client, session, site):
    first = {"utm_source": "blog", "unknown": "dropped"}
    send(client, email="a@example.com", first_touch=first, last_touch=ADS)
    [lead] = rows(session, Lead)
    assert (lead.source_platform, lead.gclid) == (SourcePlatform.GOOGLE_ADS, "click-1")
    assert lead.first_touch == {"utm_source": "blog"}
    assert lead.last_touch == ADS


def test_repeat_enquiry_joins_the_open_lead(client, session, site):
    send(client, phone="+971501234567", message="first")
    # Same person: phone matches, and the email is new.
    send(client, phone="0501234567", email="a@example.com", message="second", gclid="1")
    [contact] = rows(session, Contact)
    assert contact.email == "a@example.com"
    [lead] = rows(session, Lead)
    assert lead.source_platform == SourcePlatform.WEBSITE_FORM
    first, second = rows(session, Activity)
    assert (first.body, second.body) == ("first", "second")
    assert second.source_platform == SourcePlatform.GOOGLE_ADS


@pytest.mark.parametrize("reason", ["old", "won", "other site"])
def test_new_lead_when_the_old_one_does_not_fit(client, session, site, reason):
    send(client, email="a@example.com")
    [lead] = rows(session, Lead)
    if reason == "old":
        lead.last_activity_at = lead.last_activity_at.replace(year=2020)
    elif reason == "won":
        won = session.exec(select(PipelineStage).where(PipelineStage.name == "Won")).one()
        lead.stage_id = won.id
    else:
        other = Property(name="b", slug="b", type="website", market="UK", currency="GBP")
        session.add(other)
        session.flush()
        lead.property_id = other.id
    session.commit()
    send(client, email="A@example.com")
    assert len(rows(session, Lead)) == 2
    assert len(rows(session, Contact)) == 1


def test_a_form_never_overwrites_or_steals_saved_details(client, session, site):
    send(client, name="Real Name", phone="+971501234567")
    send(client, name="Other", email="b@example.com")
    send(client, name="Changed", phone="+971501234567", email="b@example.com")
    first, second = rows(session, Contact)
    assert (first.name, first.email) == ("Real Name", None)
    assert (second.name, second.phone) == ("Other", None)


def test_unreadable_phone_still_makes_a_lead(client, session, site):
    assert send(client, name="Test", phone="call me maybe").status_code == 201
    [activity] = rows(session, Activity)
    assert activity.body == "Phone as typed: call me maybe"


@pytest.mark.parametrize(
    ("typed", "market", "expected"),
    [
        ("98765 43210", Market.IN, "+919876543210"),
        ("020 7946 0000", Market.UK, "+442079460000"),
        ("+44 20 7946 0000", Market.OTHER, "+442079460000"),
        ("98765 43210", Market.OTHER, None),
        ("123", Market.IN, None),
    ],
)
def test_phones_use_the_sites_market(typed, market, expected):
    assert clean_phone(typed, market) == expected


def test_honeypot_saves_nothing_but_looks_fine(client, session, site):
    assert send(client, email="bot@example.com", hp_url="http://spam").status_code == 201
    assert rows(session, Lead) == []


def test_empty_honeypot_is_a_person(client, session, site):
    send(client, email="a@example.com", hp_url="")
    assert len(rows(session, Lead)) == 1


def test_needs_a_phone_or_email(client, session, site):
    response = send(client, name="No contact")
    assert response.status_code == 422
    assert "phone or an email" in response.json()["error"]


@pytest.mark.parametrize(
    ("body", "status"),
    [
        (b"not json", 400),
        (b"[]", 400),
        (b'{"name": "\\u0000"}', 400),
        (b'{"name": "\\ud800"}', 400),
        (b"[" * 9000, 400),
        (b"\xff", 400),
        (b"x" * 17_000, 413),
    ],
)
def test_bad_bodies_are_refused(client, site, body, status):
    assert client.post("/api/v1/leads", content=body).status_code == status


def test_odd_values_do_not_break_intake(client, session, site):
    response = send(
        client,
        email="a@example.com",
        name={"a": 1},
        message=12,
        utm_source="x" * 9000,
        first_touch="text",
        visitor_id=5,
    )
    assert response.status_code == 201
    assert len(rows(session, Lead)[0].utm_source) == 500


def test_rate_limit_per_visitor(client, site):
    limit = public_api.LIMITS["leads"][0]
    codes = [send(client, email="a@example.com").status_code for _ in range(limit + 1)]
    assert codes == [201] * limit + [429]


def test_visitor_address_only_trusts_our_own_proxy(monkeypatch):
    from starlette.requests import Request

    from app.config import get_settings

    request = Request(
        {
            "type": "http",
            "client": ("10.0.0.1", 1),
            "headers": [(b"x-forwarded-for", b"1.1.1.1, 2.2.2.2")],
        }
    )
    assert client_ip(request) == "10.0.0.1"
    monkeypatch.setattr(get_settings(), "trusted_proxy_hops", 1)
    assert client_ip(request) == "2.2.2.2"


def event(client, **changes):
    payload = {"type": "page_view", "visitor_id": VISITOR, "page": f"{ORIGIN}/a?x=1"} | changes
    return send(client, "events", **payload)


def test_events_keep_first_touch_and_update_last(client, session, site):
    assert event(client, first_touch={"utm_source": "blog"}, last_touch=ADS).status_code == 204
    event(client, first_touch={"utm_source": "fake"}, last_touch={"utm_source": "facebook"})
    [visitor] = rows(session, Visitor)
    assert visitor.first_touch == {"utm_source": "blog"}
    assert visitor.last_touch == {"utm_source": "facebook"}
    first, second = rows(session, Event)
    assert first.page == f"{ORIGIN}/a"
    assert first.source_platform == SourcePlatform.GOOGLE_ADS
    assert second.source_platform == SourcePlatform.META_ADS


def test_whatsapp_click_saves_its_code(client, session, site):
    assert event(client, type="wa_click", ref="A7K2QX").status_code == 204
    assert rows(session, Event)[0].meta == {"ref": "A7K2QX"}
    assert event(client, type="wa_click").status_code == 422


@pytest.mark.parametrize("bad", [{"type": "hack"}, {"type": []}, {"visitor_id": "x"}])
def test_bad_events_are_refused(client, site, bad):
    assert event(client, **bad).status_code == 422


def test_enquiry_links_the_visitor_to_the_contact(client, session, site):
    event(client)
    send(client, email="a@example.com", visitor_id=VISITOR)
    assert rows(session, Visitor)[0].contact_id == rows(session, Contact)[0].id


def test_tag_is_small_and_cached(client):
    response = client.get("/t.js")
    assert response.headers["content-type"].startswith("text/javascript")
    assert "max-age" in response.headers["cache-control"]
    assert len(response.content) < 5 * 1024
    assert not re.search(r"^\s*(//|/\*)", response.text, re.M)
