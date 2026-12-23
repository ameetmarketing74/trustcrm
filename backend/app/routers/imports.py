"""Settings > Import: upload a CSV, match its columns, check a preview, then import."""

from typing import Annotated

from fastapi import APIRouter, File, Form, Request, Response, UploadFile
from fastapi.responses import RedirectResponse
from sqlmodel import Session, select

from app.config import get_settings
from app.db import SessionDep
from app.deps import AdminDep, CsrfDep
from app.models import ImportFile, Market, Property
from app.routers.settings import MARKET_LABELS, get_or_404
from app.services import sheet_import
from app.services.filters import active_properties
from app.templating import templates

router = APIRouter(prefix="/settings/import")

PREVIEW_ROWS = 20


def _go(file: ImportFile, step: str = "") -> Response:
    return RedirectResponse(f"/settings/import/{file.id}{step}", 303)


def _upload_page(
    request: Request, session: Session, error: str = "", property_id: int = 0, market: str = ""
) -> Response:
    log = session.exec(
        select(ImportFile, Property)
        .join(Property)
        .where(ImportFile.imported_at.is_not(None))
        .order_by(ImportFile.imported_at.desc())
    ).all()
    return templates.TemplateResponse(
        request,
        "settings/import_upload.html",
        {
            "step": 1,
            "error": error,
            "properties": active_properties(session),
            "property_id": property_id,
            "markets": MARKET_LABELS,
            "market": market,
            "log": log,
        },
        status_code=422 if error else 200,
    )


@router.get("")
def upload_page(request: Request, session: SessionDep, _: AdminDep) -> Response:
    return _upload_page(request, session)


@router.post("", dependencies=[CsrfDep])
def upload(
    request: Request,
    session: SessionDep,
    _: AdminDep,
    file: Annotated[UploadFile | None, File()] = None,
    property_id: Annotated[int, Form(ge=0, lt=2**63)] = 0,
    market: Annotated[str, Form(max_length=10)] = "",
) -> Response:
    def again(error: str) -> Response:
        return _upload_page(request, session, error, property_id, market)

    if file is None or not file.filename:
        return again("Choose a CSV file.")
    chosen = session.get(Property, property_id)
    if chosen is None or not chosen.active:
        return again("Choose what these leads are for.")
    if market not in list(Market):
        return again("Choose a market.")
    try:
        headers, rows = sheet_import.read_csv(file.file.read(sheet_import.MAX_BYTES + 1))
    except sheet_import.BadFile as error:
        return again(str(error))

    sheet_import.delete_old_drafts(session)
    draft = ImportFile(
        filename=file.filename.replace("\0", "")[:200],
        property_id=chosen.id,
        market=Market(market),
        headers=headers,
        rows=rows,
        mapping=sheet_import.guess_mapping(headers),
    )
    session.add(draft)
    session.commit()
    return _go(draft)


def _map_page(request: Request, file: ImportFile, error: str = "") -> Response:
    samples = [
        next((row[i][:60] for row in file.rows or [] if row[i]), "")
        for i in range(len(file.headers))
    ]
    return templates.TemplateResponse(
        request,
        "settings/import_map.html",
        {
            "step": 2,
            "file": file,
            "error": error,
            "fields": {name: label for name, (label, _hints) in sheet_import.FIELDS.items()},
            "channels": {name: channel[0] for name, channel in sheet_import.CHANNELS.items()},
            "samples": samples,
        },
        status_code=422 if error else 200,
    )


@router.get("/{file_id}")
def map_page(request: Request, session: SessionDep, _: AdminDep, file_id: int) -> Response:
    file = get_or_404(session, ImportFile, file_id)
    if file.imported_at:
        return templates.TemplateResponse(
            request,
            "settings/import_done.html",
            {"file": file, "property": session.get(Property, file.property_id)},
        )
    return _map_page(request, file)


@router.post("/{file_id}", dependencies=[CsrfDep])
async def save_mapping(
    request: Request, session: SessionDep, _: AdminDep, file_id: int
) -> Response:
    file = get_or_404(session, ImportFile, file_id)
    if file.imported_at:
        return _go(file)
    form = await request.form()
    columns = {str(number) for number in range(len(file.headers))}
    fields = {name: int(form[name]) for name in sheet_import.FIELDS if form.get(name) in columns}
    channel = form.get("channel")
    file.mapping = {
        "fields": fields,
        "channel": channel if channel in sheet_import.CHANNELS else "whatsapp",
    }
    if not fields.keys() & {"company", "name"}:
        return _map_page(request, file, "Choose the column with the business or person's name.")
    if len(set(fields.values())) < len(fields):
        return _map_page(request, file, "One column is chosen twice. Use each column once.")
    session.commit()
    return _go(file, "/preview")


@router.get("/{file_id}/preview")
def preview_page(request: Request, session: SessionDep, _: AdminDep, file_id: int) -> Response:
    file = get_or_404(session, ImportFile, file_id)
    if file.imported_at or not file.mapping["fields"].keys() & {"company", "name"}:
        return _go(file)
    result = sheet_import.preview(session, file, get_settings().tz)
    return templates.TemplateResponse(
        request,
        "settings/import_preview.html",
        {
            "step": 3,
            "file": file,
            "property": session.get(Property, file.property_id),
            "result": result,
            "rows": result.rows[:PREVIEW_ROWS],
        },
    )


@router.post("/{file_id}/run", dependencies=[CsrfDep])
def run_import(session: SessionDep, _: AdminDep, file_id: int) -> Response:
    file = get_or_404(session, ImportFile, file_id)
    if not file.imported_at and not file.mapping["fields"].keys() & {"company", "name"}:
        return _go(file)
    sheet_import.run(session, file_id, get_settings().tz)
    return _go(file)
