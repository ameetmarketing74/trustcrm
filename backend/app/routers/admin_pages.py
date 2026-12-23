"""Admin shell: the leads inbox, and a plain page for sections not built yet."""

from fastapi import APIRouter, HTTPException, Request, Response

from app.config import get_settings
from app.db import SessionDep
from app.deps import AdminDep
from app.models import SourcePlatform
from app.models.base import utcnow
from app.services.filters import (
    DATE_RANGES,
    Filters,
    active_properties,
    count_leads,
    latest_leads,
)
from app.templating import NAV, templates

router = APIRouter()

LATEST = 200  # Chunk 4 adds pages, search and the lead page itself.


@router.get("/leads")
def leads_inbox(
    request: Request,
    session: SessionDep,
    _: AdminDep,
    source: str = "",
    property_id: str = "",
    dates: str = "",
) -> Response:
    filters = Filters.parse(source, property_id, dates)
    now, tz = utcnow(), get_settings().tz
    return templates.TemplateResponse(
        request,
        "leads.html",
        {
            "filters": filters,
            "sources": list(SourcePlatform),
            "properties": active_properties(session),
            "date_ranges": DATE_RANGES,
            "lead_count": count_leads(session, filters, now, tz),
            "leads": latest_leads(session, filters, now, tz, LATEST),
        },
    )


@router.get("/")
@router.get("/{section}")
def not_built_yet(request: Request, _: AdminDep, section: str = "") -> Response:
    for label, path, _icon, chunk in NAV:
        if path == f"/{section}" and chunk is not None:
            return templates.TemplateResponse(
                request, "not_built_yet.html", {"title": label, "chunk": chunk}
            )
    raise HTTPException(404, "There is no page at this address.")
