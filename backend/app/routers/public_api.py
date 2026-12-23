"""Open to the internet: leads and visits from the sites, and the tracking tag itself."""

import json
from functools import lru_cache
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from app.config import TAG_FILE
from app.db import SessionDep
from app.models import Property
from app.services import intake, site_keys
from app.services.rate_limit import client_ip, limiter

router = APIRouter()

MAX_BODY_BYTES = 16 * 1024
# Requests per minute: (from one visitor, for one site in total)
LIMITS = {"leads": (10, 60), "events": (120, 1200)}


async def read_payload(request: Request) -> dict[str, Any]:
    """JSON with any content type: browsers can only send beacons as plain text."""
    body = b""
    async for part in request.stream():
        body += part
        if len(body) > MAX_BODY_BYTES:
            raise HTTPException(413, "That is too much data for one request.")
    try:
        payload = json.loads(body)
        # Postgres can't store these characters, so refuse them here.
        if "\0" in _all_text(payload):
            raise ValueError
    except (ValueError, RecursionError):
        raise HTTPException(400, "The request body must be valid JSON.") from None
    if not isinstance(payload, dict):
        raise HTTPException(400, "The request body must be a JSON object.")
    return payload


def _all_text(value: Any) -> str:
    """Every string in the payload. Encoding it fails on broken Unicode."""
    if isinstance(value, dict):
        return "".join(_all_text(part) for pair in value.items() for part in pair)
    if isinstance(value, list):
        return "".join(_all_text(part) for part in value)
    if isinstance(value, str):
        value.encode()
        return value
    return ""


PayloadDep = Annotated[dict[str, Any], Depends(read_payload)]


def _cors(origin: str) -> dict[str, str]:
    return {"Access-Control-Allow-Origin": origin, "Vary": "Origin"}


def _check_site(
    request: Request, session: SessionDep, payload: dict[str, Any], kind: str
) -> tuple[Property, dict[str, str]]:
    per_visitor, per_site = LIMITS[kind]
    limiter.check(f"{kind}:visitor", client_ip(request), per_visitor)
    in_body = payload.pop("site_key", None)
    key = request.headers.get("x-site-key") or in_body
    origin = request.headers.get("origin", "")
    site = site_keys.find_site(session, key, origin) if isinstance(key, str) else None
    if site is None:
        raise HTTPException(403, "Unknown site key, or this address is not allowed to use it.")
    limiter.check(f"{kind}:site", str(site.id), per_site)
    return site, _cors(origin)


@router.post("/api/v1/leads")
def create_lead(request: Request, session: SessionDep, payload: PayloadDep) -> Response:
    site, headers = _check_site(request, session, payload, "leads")
    # Only bots fill the hidden field. They get the same answer, and nothing is saved.
    if not payload.pop(intake.HONEYPOT, None):
        try:
            intake.save_lead(session, site, payload)
        except intake.InvalidPayload as error:
            raise HTTPException(422, str(error), headers=headers) from None
    return JSONResponse({"ok": True}, status_code=201, headers=headers)


@router.post("/api/v1/events")
def create_event(request: Request, session: SessionDep, payload: PayloadDep) -> Response:
    site, headers = _check_site(request, session, payload, "events")
    try:
        intake.save_event(session, site, payload)
    except intake.InvalidPayload as error:
        raise HTTPException(422, str(error), headers=headers) from None
    return Response(status_code=204, headers=headers)


@router.options("/api/v1/leads")
@router.options("/api/v1/events")
def preflight(request: Request, session: SessionDep) -> Response:
    origin = request.headers.get("origin", "")
    if not site_keys.origin_is_known(session, origin):
        raise HTTPException(403, "This address is not allowed.")
    return Response(
        status_code=204,
        headers=_cors(origin)
        | {
            "Access-Control-Allow-Methods": "POST",
            "Access-Control-Allow-Headers": "Content-Type, X-Site-Key",
            "Access-Control-Max-Age": "3600",
        },
    )


@lru_cache
def tag_source() -> str:
    """The tag without its comment lines and indentation, to keep it under 5 KB."""
    lines = (line.strip() for line in TAG_FILE.read_text("utf-8").splitlines())
    return "\n".join(line for line in lines if line and not line.startswith(("//", "/*")))


@router.get("/t.js")
def tracking_tag() -> Response:
    return Response(
        tag_source(),
        media_type="text/javascript",
        headers={"Cache-Control": "public, max-age=3600"},
    )
