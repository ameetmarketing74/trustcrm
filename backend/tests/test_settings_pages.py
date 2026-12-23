import pytest
from sqlmodel import select

from app.models import AuditLog, Market, Property, SiteKey
from app.services.site_keys import clean_origin
from tests.conftest import csrf_from
from tests.test_auth import log_in

SITE = {
    "name": "Example Site",
    "type": "website",
    "domain_or_package": "https://WWW.Example.com/contact",
    "market": "UK",
    "currency": "GBP",
}


@pytest.fixture
def signed_in(client, admin):
    log_in(client)
    return client


def submit(client, path, data, page=None):
    token = csrf_from(client.get(page or path).text)
    return client.post(path, data={"csrf_token": token, **data})


def add_site(client, session) -> Property:
    assert submit(client, "/settings/properties/new", SITE).status_code == 303
    return session.exec(select(Property)).one()


def add_key(client, session, site, origins="") -> SiteKey:
    data = {"property_id": site.id, "origins": origins}
    assert submit(client, "/settings/site-keys/new", data).status_code == 303
    return session.exec(select(SiteKey)).one()


def test_add_site_then_key_then_lead_shows_in_the_inbox(signed_in, session):
    site = add_site(signed_in, session)
    assert (site.slug, site.domain_or_package) == ("example-site", "www.example.com")
    key = add_key(signed_in, session, site)
    assert key.public_key.startswith("example-site_")
    assert key.allowed_origins == ["https://example.com", "https://www.example.com"]

    page = signed_in.get(f"/settings/site-keys/{key.id}").text
    assert (
        f"data-site=&#34;{key.public_key}&#34;" in page or f'data-site="{key.public_key}"' in page
    )

    sent = signed_in.post(
        "/api/v1/leads",
        json={"name": "<b>Test</b>", "email": "a@example.com", "utm_source": "newsletter"},
        headers={"Origin": "https://example.com", "X-Site-Key": key.public_key},
    )
    assert sent.status_code == 201
    inbox = signed_in.get("/leads").text
    assert "&lt;b&gt;Test" in inbox and "<b>Test" not in inbox
    assert '<span class="tag source">Website form</span>' in inbox
    assert '<span class="tag site">Example Site</span>' in inbox
    assert "<td>newsletter</td>" in inbox


def test_two_sites_with_one_name_get_different_slugs(signed_in, session):
    add_site(signed_in, session)
    submit(signed_in, "/settings/properties/new", SITE)
    assert set(session.exec(select(Property.slug)).all()) == {"example-site", "example-site-2"}


@pytest.mark.parametrize(
    "bad",
    [
        {"name": " "},
        {"type": "blog"},
        {"market": "Mars"},
        {"currency": "XXX"},
        {"domain_or_package": ""},
        {"domain_or_package": "not a site"},
    ],
)
def test_bad_property_is_explained(signed_in, session, bad):
    response = submit(signed_in, "/settings/properties/new", SITE | bad)
    assert response.status_code == 422
    assert 'role="alert"' in response.text
    assert session.exec(select(Property)).all() == []


def test_change_and_switch_off_a_site(signed_in, session):
    site = add_site(signed_in, session)
    path = f"/settings/properties/{site.id}"
    submit(signed_in, path, SITE | {"market": "AE"})  # The "On" box is left unticked.
    session.refresh(site)
    assert (site.market, site.active) == (Market.AE, False)
    log = session.exec(select(AuditLog).where(AuditLog.action == "property_changed")).one()
    assert (log.before["market"], log.after["market"]) == ("UK", "AE")


def test_change_and_revoke_a_key(signed_in, session):
    key = add_key(signed_in, session, add_site(signed_in, session))
    path = f"/settings/site-keys/{key.id}"
    submit(signed_in, path, {"origins": "https://a.example.com\nhttp://localhost:4321"})
    session.refresh(key)
    assert key.allowed_origins == ["https://a.example.com", "http://localhost:4321"]

    assert submit(signed_in, path, {"origins": "http://a.example.com"}).status_code == 422

    submit(signed_in, f"{path}/revoke", {}, page=path)
    session.refresh(key)
    assert not key.active
    assert "This key is revoked" in signed_in.get(path).text
    actions = session.exec(select(AuditLog.action).order_by(AuditLog.id)).all()
    assert actions[-3:] == ["site_key_created", "site_key_changed", "site_key_revoked"]


@pytest.mark.parametrize("row_id", ["999", "9" * 30])
def test_missing_rows_are_404(signed_in, row_id):
    assert signed_in.get(f"/settings/properties/{row_id}").status_code == 404
    assert signed_in.get(f"/settings/site-keys/{row_id}").status_code == 404


@pytest.mark.parametrize("path", ["/settings/properties", "/settings/site-keys/new"])
def test_settings_need_a_login(client, admin, path):
    assert client.get(path).headers["location"] == "/login"


@pytest.mark.parametrize("path", ["properties/new", "site-keys/new", "site-keys/1/revoke"])
def test_settings_forms_need_a_csrf_token(signed_in, path):
    assert signed_in.post(f"/settings/{path}", data=SITE).status_code == 403


@pytest.mark.parametrize("bad", ["", "ftp://a.com", "http://a.com", "a", "https://a.com:x", "[::1"])
def test_bad_origins(bad):
    with pytest.raises(ValueError):
        clean_origin(bad)
