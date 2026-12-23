from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest
from sqlmodel import select

from app.models import Contact, Lead, Market, PipelineStage, Property, PropertyType, SourcePlatform
from app.services.filters import Filters, count_leads
from app.templating import NAV
from tests.test_auth import log_in

IST = ZoneInfo("Asia/Kolkata")
# 02:00 on 10 March in India, still 9 March in UTC.
NOW = datetime(2026, 3, 9, 20, 30, tzinfo=UTC)


@pytest.fixture
def site(session) -> Property:
    contact = Contact(name="Test Person", email="person@example.com")
    site = Property(
        name="example.com",
        slug="example-com",
        type=PropertyType.WEBSITE,
        market=Market.UK,
        currency="GBP",
    )
    session.add_all([contact, site])
    session.flush()
    stage = session.exec(select(PipelineStage).where(PipelineStage.name == "New")).one()
    for source, seen in [
        (SourcePlatform.WEBSITE_FORM, datetime(2026, 3, 9, 19, 0, tzinfo=UTC)),  # 10 Mar, India
        (SourcePlatform.WHATSAPP, datetime(2026, 3, 9, 18, 0, tzinfo=UTC)),  # 9 Mar, India
        (SourcePlatform.WHATSAPP, datetime(2026, 1, 1, tzinfo=UTC)),
    ]:
        session.add(
            Lead(
                contact_id=contact.id,
                property_id=site.id,
                source_platform=source,
                stage_id=stage.id,
                first_seen_at=seen,
            )
        )
    session.commit()
    return site


def test_healthz_needs_no_login(client):
    response = client.get("/healthz")
    assert (response.status_code, response.json()) == (200, {"status": "ok"})


def test_every_nav_link_opens(client, admin):
    log_in(client)
    for label, path, _icon, _chunk in NAV:
        page = client.get(path)
        assert page.status_code == 200, path
        assert f'<a href="{path}" aria-current="page">' in page.text, label


def test_unknown_page_is_404(client, admin):
    log_in(client)
    assert client.get("/nothing-here").status_code == 404


def test_api_docs_are_off(client):
    assert client.get("/openapi.json").status_code != 200


def test_security_headers(client):
    headers = client.get("/login").headers
    assert "frame-ancestors 'none'" in headers["content-security-policy"]
    assert headers["cache-control"] == "no-store"


@pytest.mark.parametrize(
    ("dates", "expected"), [("", 3), ("today", 1), ("7d", 2), ("30d", 2), ("month", 2)]
)
def test_date_filter_uses_indian_days(session, site, dates, expected):
    assert count_leads(session, Filters(dates=dates), NOW, IST) == expected


def test_source_and_site_filters(session, site):
    whatsapp = Filters(source=SourcePlatform.WHATSAPP, property_id=site.id)
    assert count_leads(session, whatsapp, NOW, IST) == 2
    assert count_leads(session, Filters(property_id=site.id + 1), NOW, IST) == 0


def test_inbox_with_leads_does_not_claim_to_be_empty(client, admin, site):
    log_in(client)
    assert "3 leads saved" in client.get("/leads").text
    filtered = client.get("/leads", params={"source": "email", "property_id": site.id}).text
    assert "No leads match these filters" in filtered
    assert '<option value="email" selected>' in filtered


def test_unknown_filter_values_mean_all():
    assert not Filters.parse("carrier_pigeon", "1; drop table", "someday").active
    assert not Filters.parse("", "9" * 40, "").active
