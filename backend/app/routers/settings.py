"""Settings: the sites, apps and offers, and the keys sites use to send leads."""

import re
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from sqlmodel import Session, select

from app.config import get_settings
from app.db import SessionDep
from app.deps import AdminDep, CsrfDep
from app.models import Market, Property, PropertyType, SiteKey
from app.services import audit, site_keys
from app.templating import templates

router = APIRouter(prefix="/settings")

MARKET_LABELS = {
    Market.IN: "India",
    Market.AE: "UAE",
    Market.UK: "United Kingdom",
    Market.US: "United States",
    Market.OTHER: "Other",
}
CURRENCIES = ["INR", "AED", "GBP", "USD", "QAR", "SAR", "EUR"]
TYPE_LABELS = {
    PropertyType.WEBSITE: "Website",
    PropertyType.APP: "App",
    PropertyType.OFFER: "Offer",
}

Text = Annotated[str, Form(max_length=200)]


def get_or_404(session: Session, table: type, row_id: int):
    row = session.get(table, row_id) if row_id < 2**63 else None
    if row is None:
        raise HTTPException(404, "There is no page at this address.")
    return row


def _slug(session: Session, name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60] or "property"
    taken = set(session.exec(select(Property.slug).where(Property.slug.startswith(base))).all())
    slug, number = base, 2
    while slug in taken:
        slug, number = f"{base}-{number}", number + 1
    return slug


def _summary(row: Property) -> dict[str, str | bool | None]:
    names = ("name", "type", "domain_or_package", "market", "currency", "active")
    return {name: getattr(row, name) for name in names}


@router.get("")
def settings_home(request: Request, _: AdminDep) -> Response:
    return templates.TemplateResponse(request, "settings/index.html")


# --- Sites, apps and offers -------------------------------------------------


def _property_form(
    request: Request, values: dict, row: Property | None = None, error: str = ""
) -> Response:
    return templates.TemplateResponse(
        request,
        "settings/property_form.html",
        {
            "row": row,
            "values": values,
            "error": error,
            "types": TYPE_LABELS,
            "markets": MARKET_LABELS,
            "currencies": CURRENCIES,
        },
        status_code=422 if error else 200,
    )


def _property_error(values: dict) -> str:
    if not values["name"]:
        return "Give it a name."
    if values["type"] not in list(PropertyType):
        return "Choose website, app or offer."
    if values["market"] not in list(Market):
        return "Choose a market."
    if values["currency"] not in CURRENCIES:
        return "Choose a currency."
    if values["type"] == PropertyType.WEBSITE:
        try:
            site_keys.clean_origin(values["domain_or_package"])
        except ValueError:
            return "Type the website's address, such as example.com."
    return ""


@router.get("/properties")
def properties(request: Request, session: SessionDep, _: AdminDep) -> Response:
    rows = session.exec(select(Property).order_by(Property.active.desc(), Property.name)).all()
    return templates.TemplateResponse(
        request,
        "settings/properties.html",
        {"rows": rows, "types": TYPE_LABELS, "markets": MARKET_LABELS},
    )


@router.get("/properties/new")
def new_property(request: Request, _: AdminDep) -> Response:
    return _property_form(request, {"type": "website", "market": "IN", "currency": "INR"})


@router.get("/properties/{row_id}")
def edit_property(request: Request, session: SessionDep, _: AdminDep, row_id: int) -> Response:
    row = get_or_404(session, Property, row_id)
    return _property_form(request, _summary(row), row)


# Decorators register from the bottom up, and "/new" has to be tried first.
@router.post("/properties/{row_id}", dependencies=[CsrfDep])
@router.post("/properties/new", dependencies=[CsrfDep])
def save_property(
    request: Request,
    session: SessionDep,
    _: AdminDep,
    row_id: int | None = None,
    name: Text = "",
    type: Text = "",
    domain_or_package: Text = "",
    market: Text = "",
    currency: Text = "",
    active: Text = "",
) -> Response:
    row = None if row_id is None else get_or_404(session, Property, row_id)
    values = {
        "name": name.strip(),
        "type": type,
        "domain_or_package": domain_or_package.strip(),
        "market": market,
        "currency": currency,
        "active": row is None or active == "yes",
    }
    if error := _property_error(values):
        return _property_form(request, values, row, error)
    if type == PropertyType.WEBSITE:
        values["domain_or_package"] = site_keys.clean_origin(domain_or_package).split("://")[1]

    before = _summary(row) if row else None
    if row is None:
        row = Property(slug=_slug(session, values["name"]), **_typed(values))
        session.add(row)
    else:
        for field, value in _typed(values).items():
            setattr(row, field, value)
    session.flush()
    audit.record(
        session,
        actor="amit",
        action="property_changed" if before else "property_added",
        entity="property",
        entity_id=row.id,
        before=before,
        after=_summary(row),
    )
    session.commit()
    return RedirectResponse("/settings/properties", 303)


def _typed(values: dict) -> dict:
    return values | {
        "type": PropertyType(values["type"]),
        "market": Market(values["market"]),
        "domain_or_package": values["domain_or_package"] or None,
    }


# --- Site keys --------------------------------------------------------------


def _key_form(
    request: Request,
    session: Session,
    row: SiteKey | None = None,
    error: str = "",
    origins: str | None = None,
    property_id: int | None = None,
) -> Response:
    sites = session.exec(
        select(Property)
        .where(Property.active, Property.type == PropertyType.WEBSITE)
        .order_by(Property.name)
    ).all()
    if origins is None:
        origins = "\n".join(row.allowed_origins) if row else ""
    return templates.TemplateResponse(
        request,
        "settings/site_key_form.html",
        {
            "row": row,
            "site": session.get(Property, row.property_id) if row else None,
            "sites": sites,
            "origins": origins,
            "property_id": property_id,
            "error": error,
            "base_url": get_settings().app_base_url.rstrip("/"),
        },
        status_code=422 if error else 200,
    )


@router.get("/site-keys")
def list_site_keys(request: Request, session: SessionDep, _: AdminDep) -> Response:
    rows = session.exec(
        select(SiteKey, Property)
        .join(Property)
        .order_by(SiteKey.active.desc(), Property.name, SiteKey.id)
    ).all()
    return templates.TemplateResponse(request, "settings/site_keys.html", {"rows": rows})


@router.get("/site-keys/new")
def new_site_key(request: Request, session: SessionDep, _: AdminDep) -> Response:
    return _key_form(request, session)


@router.get("/site-keys/{row_id}")
def edit_site_key(request: Request, session: SessionDep, _: AdminDep, row_id: int) -> Response:
    return _key_form(request, session, get_or_404(session, SiteKey, row_id))


@router.post("/site-keys/new", dependencies=[CsrfDep])
def create_site_key(
    request: Request,
    session: SessionDep,
    _: AdminDep,
    property_id: Annotated[int, Form(ge=0, lt=2**63)] = 0,
    origins: Annotated[str, Form(max_length=2000)] = "",
) -> Response:
    site = session.get(Property, property_id)
    if site is None or site.type != PropertyType.WEBSITE or not site.active:
        return _key_form(request, session, error="Choose a website.", origins=origins)
    # Left empty, the key works on the site's own address, with and without www.
    bare = (site.domain_or_package or "").removeprefix("www.")
    try:
        allowed = site_keys.clean_origins(origins if origins.strip() else f"{bare}\nwww.{bare}")
    except ValueError as error:
        return _key_form(
            request, session, error=str(error), origins=origins, property_id=property_id
        )
    row = SiteKey(
        property_id=site.id, public_key=site_keys.new_public_key(site), allowed_origins=allowed
    )
    session.add(row)
    session.flush()
    _audit_key(session, "site_key_created", row, None)
    session.commit()
    return RedirectResponse(f"/settings/site-keys/{row.id}", 303)


@router.post("/site-keys/{row_id}", dependencies=[CsrfDep])
def change_origins(
    request: Request,
    session: SessionDep,
    _: AdminDep,
    row_id: int,
    origins: Annotated[str, Form(max_length=2000)] = "",
) -> Response:
    row = get_or_404(session, SiteKey, row_id)
    try:
        allowed = site_keys.clean_origins(origins)
    except ValueError as error:
        return _key_form(request, session, row, str(error), origins)
    before = _key_summary(row)
    row.allowed_origins = allowed
    _audit_key(session, "site_key_changed", row, before)
    session.commit()
    return RedirectResponse("/settings/site-keys", 303)


@router.post("/site-keys/{row_id}/revoke", dependencies=[CsrfDep])
def revoke_site_key(session: SessionDep, _: AdminDep, row_id: int) -> Response:
    row = get_or_404(session, SiteKey, row_id)
    if row.active:
        before = _key_summary(row)
        row.active = False
        _audit_key(session, "site_key_revoked", row, before)
        session.commit()
    return RedirectResponse("/settings/site-keys", 303)


def _key_summary(row: SiteKey) -> dict:
    return {
        "public_key": row.public_key,
        "allowed_origins": list(row.allowed_origins),
        "active": row.active,
    }


def _audit_key(session: Session, action: str, row: SiteKey, before: dict | None) -> None:
    audit.record(
        session,
        actor="amit",
        action=action,
        entity="site_key",
        entity_id=row.id,
        before=before,
        after=_key_summary(row),
    )
