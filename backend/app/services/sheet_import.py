"""Turns an outreach sheet, saved as CSV, into leads."""

import csv
import io
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlmodel import Session, func, select

from app.models import (
    Activity,
    ActivityActor,
    ActivityType,
    Contact,
    ImportFile,
    Lead,
    Market,
    PipelineStage,
    SourcePlatform,
)
from app.models.base import utcnow
from app.services import audit, contacts
from app.services.intake import CLOSED_STAGES, lock_intake

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 5000

# field: (label, headings that suggest it). A heading matches if it starts with one of these.
FIELDS = {
    "company": ("Business name", ("clinic", "business", "company")),
    "name": ("Contact person", ("name", "contact name", "contact person")),
    "whatsapp": ("WhatsApp or mobile", ("whatsapp", "mobile")),
    "phone": ("Other phone", ("main phone", "phone")),
    "email": ("Email", ("public email", "email")),
    "country": ("Country", ("country",)),
    "status": ("Status", ("status",)),
    "sent_on": ("Sent on", ("sent on",)),
    "message": ("Message sent", ("first message",)),
    "response": ("Response", ("response", "resonse", "reply")),
    "notes": ("Notes", ("notes",)),
}
CHANNELS = {
    "whatsapp": ("WhatsApp", ActivityType.WA_OUT, ActivityType.WA_IN),
    "email": ("Email", ActivityType.EMAIL, ActivityType.EMAIL),
}
STAGE_FOR_STATUS = {
    "": "New",
    "not sent": "New",
    "not contacted": "New",
    "sent": "Contacted",
    "replied": "Replied",
    "bounced": "Lost",
}
# Day before month, as in India and the UK.
DATE_FORMATS = ("%d %b %Y", "%d %B %Y", "%d-%b-%Y", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d")
SHEET_ERRORS = ("#ERROR!", "#REF!", "#N/A", "#VALUE!", "#NAME?", "#DIV/0!", "#NUM!", "#NULL!")
COUNTRY_NAMES = {
    Market.IN: "India",
    Market.AE: "UAE",
    Market.UK: "United Kingdom",
    Market.US: "United States",
}


class BadFile(ValueError):
    """The message is shown to Amit."""


def read_csv(data: bytes) -> tuple[list[str], list[list[str]]]:
    if len(data) > MAX_BYTES:
        raise BadFile("That file is over 2 MB. Split it into smaller files.")
    if b"\0" in data:
        raise BadFile("That isn't a CSV file. In Google Sheets, use File > Download > CSV.")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")  # What Excel on Windows often saves.
    try:
        table = [[cell.strip() for cell in row] for row in csv.reader(io.StringIO(text))]
    except csv.Error:
        raise BadFile("That file couldn't be read as a CSV.") from None
    table = [row for row in table if any(row)]
    if len(table) < 2:
        raise BadFile("The file needs a row of headings and at least one row under it.")
    if len(table) > MAX_ROWS + 1:
        raise BadFile(f"That file has more than {MAX_ROWS} rows. Split it into smaller files.")
    headers, rows = table[0], table[1:]
    width = max(len(row) for row in table)
    headers += [""] * (width - len(headers))
    headers = [header or f"Column {number}" for number, header in enumerate(headers, start=1)]
    return headers, [row + [""] * (width - len(row)) for row in rows]


def guess_mapping(headers: list[str]) -> dict:
    """A starting point for Amit to check. Exact headings win over ones that only start alike."""
    lowered = [header.lower() for header in headers]
    fields: dict[str, int] = {}
    for name, (_label, hints) in FIELDS.items():
        exact = [i for i, header in enumerate(lowered) if header in hints]
        close = [i for i, header in enumerate(lowered) if header.startswith(hints)]
        free = [i for i in exact + close if i not in fields.values()]
        if free:
            fields[name] = free[0]
    by_email = any(header.startswith("send by email") for header in lowered)
    return {"fields": fields, "channel": "email" if by_email else "whatsapp"}


def parse_day(text: str, tz: ZoneInfo) -> datetime | None:
    """Midday in Amit's time zone, because the sheet only has the date."""
    for pattern in DATE_FORMATS:
        try:
            day = datetime.strptime(" ".join(text.split()), pattern)
        except ValueError:
            continue
        return datetime.combine(day, time(12), tz) if day.year >= 2000 else None
    return None


@dataclass
class RowResult:
    number: int  # Counting rows with something in them. The headings are row 1.
    who: str = ""
    phone: str | None = None
    email: str | None = None
    stage: str = ""
    sent_on: str = ""
    response: str = ""
    outcome: str = "new"  # new, matched or skipped
    warnings: list[str] = field(default_factory=list)


@dataclass
class ImportResult:
    rows: list[RowResult]

    def count(self, outcome: str) -> int:
        return sum(row.outcome == outcome for row in self.rows)

    @property
    def stages(self) -> dict[str, int]:
        return dict(Counter(row.stage for row in self.rows if row.outcome != "skipped"))

    @property
    def warnings(self) -> list[tuple[RowResult, str]]:
        return [(row, warning) for row in self.rows for warning in row.warnings]


def preview(session: Session, file: ImportFile, tz: ZoneInfo) -> ImportResult:
    """Runs the real import, then undoes it, so the preview can't differ from the result."""
    try:
        return _import_rows(session, file, tz)
    finally:
        session.rollback()


def run(session: Session, file_id: int, tz: ZoneInfo) -> None:
    """Imports once, even if the button is pressed twice. All rows are saved, or none."""
    file = session.exec(select(ImportFile).where(ImportFile.id == file_id).with_for_update()).one()
    if file.imported_at is not None:
        return
    result = _import_rows(session, file, tz)
    file.new_leads = result.count("new")
    file.matched_leads = result.count("matched")
    file.skipped_rows = result.count("skipped")
    file.imported_at = utcnow()
    file.rows = None
    audit.record(
        session,
        actor="amit",
        action="leads_imported",
        entity="import_file",
        entity_id=file.id,
        after={
            "filename": file.filename,
            "new": file.new_leads,
            "matched": file.matched_leads,
            "skipped": file.skipped_rows,
        },
    )
    session.commit()


def delete_old_drafts(session: Session) -> None:
    """Uploads that were never imported still hold people's details, so drop them after a day."""
    old = session.exec(
        select(ImportFile).where(
            ImportFile.imported_at.is_(None), ImportFile.created_at < utcnow() - timedelta(days=1)
        )
    ).all()
    for draft in old:
        session.delete(draft)


def _import_rows(session: Session, file: ImportFile, tz: ZoneInfo) -> ImportResult:
    lock_intake(session)
    stages = {stage.name: stage for stage in session.exec(select(PipelineStage)).all()}
    return ImportResult(
        [
            _import_row(session, file, stages, number, row, tz)
            for number, row in enumerate(file.rows or [], start=2)
        ]
    )


def _import_row(
    session: Session,
    file: ImportFile,
    stages: dict[str, PipelineStage],
    number: int,
    row: list[str],
    tz: ZoneInfo,
) -> RowResult:
    columns = file.mapping["fields"]

    def cell(name: str) -> str:
        text = row[columns[name]] if name in columns else ""
        return "" if text.upper().startswith(SHEET_ERRORS) else text

    numbers = [cell("whatsapp"), cell("phone")]
    phone = next((p for p in (contacts.first_phone(t, file.market) for t in numbers) if p), None)
    email = contacts.first_email(cell("email"))
    company, person = cell("company")[:200] or None, cell("name")[:200] or None
    result = RowResult(
        number=number,
        who=company or person or "",
        phone=phone,
        email=email,
        sent_on=cell("sent_on"),
        response=cell("response"),
    )
    if not (company or person or phone or email):
        result.outcome = "skipped"
        result.warnings.append("No name, phone or email, so this row is skipped.")
        return result
    if not phone and not email:
        result.warnings.append("No phone or email could be read.")

    status = " ".join(cell("status").lower().split())
    if status not in STAGE_FOR_STATUS:
        result.warnings.append(f"Status “{cell('status')}” isn't known, so the stage is New.")
    stage = stages[STAGE_FOR_STATUS.get(status, "New")]
    sent_at = parse_day(cell("sent_on"), tz)
    if cell("sent_on") and sent_at is None:
        result.warnings.append(f"“Sent on” date “{cell('sent_on')}” couldn't be read.")

    now = utcnow()
    seen_at = min(sent_at or now, now)
    contact = _find_contact(session, file, phone, email, company, person)
    if contact is None:
        contact = contacts.find_or_create(
            session,
            phone=phone,
            email=email,
            name=person,
            company=company,
            country=cell("country")[:100] or COUNTRY_NAMES.get(file.market),
        )
    lead = _find_lead(session, contact.id, file.property_id)
    if lead is None:
        lead = Lead(
            contact_id=contact.id,
            property_id=file.property_id,
            source_platform=SourcePlatform.MANUAL_IMPORT,
            stage_id=stage.id,
            first_seen_at=seen_at,
            last_activity_at=seen_at,
            # The whole row, so nothing tracked in the sheet is lost.
            raw_payload={"import_file": file.id, "row": dict(zip(file.headers, row, strict=True))},
        )
        session.add(lead)
        session.flush()
    else:
        result.outcome = "matched"
        _move_forward(session, lead, stages, stage)
    result.stage = next(name for name, found in stages.items() if found.id == lead.stage_id)

    _label, sent_type, reply_type = CHANNELS[file.mapping["channel"]]
    other = [text for text in numbers if text and contacts.first_phone(text, file.market) != phone]
    extra = [text for text in numbers if text and text not in other and _has_more(text, phone)]
    timeline = []
    if cell("sent_on"):
        body = cell("message") or "First message sent"
        if sent_at is None:
            body += f"\nSent on: {cell('sent_on')}"
        timeline.append((sent_type, ActivityActor.AMIT, seen_at, body))
    if status == "bounced":
        timeline.append((ActivityType.NOTE, ActivityActor.SYSTEM, now, "The message bounced."))
    if cell("response"):
        body = f"Reply, from the sheet: {cell('response')}"
        timeline.append((reply_type, ActivityActor.SYSTEM, now, body))
    if cell("notes"):
        timeline.append((ActivityType.NOTE, ActivityActor.AMIT, now, cell("notes")))
    if other or extra:
        body = "Phone numbers in the sheet: " + "; ".join(dict.fromkeys(extra + other))
        timeline.append((ActivityType.NOTE, ActivityActor.SYSTEM, now, body))
    _add_to_timeline(session, lead, timeline)
    return result


def _has_more(text: str, phone: str | None) -> bool:
    """True if a phone cell says more than the number we saved."""
    digits = "".join(char for char in text if char.isdigit())
    return phone is None or len(digits) > len(phone) or any(char.isalpha() for char in text)


def _find_contact(
    session: Session,
    file: ImportFile,
    phone: str | None,
    email: str | None,
    company: str | None,
    person: str | None,
) -> Contact | None:
    """Rows with no phone or email are matched by name, so importing twice adds nothing."""
    if phone or email:
        return None  # contacts.find_or_create does the matching.
    return session.exec(
        select(Contact)
        .join(Lead)
        .where(
            Lead.property_id == file.property_id,
            Lead.source_platform == SourcePlatform.MANUAL_IMPORT,
            func.coalesce(Contact.company, "") == (company or ""),
            func.coalesce(Contact.name, "") == (person or ""),
        )
    ).first()


def _find_lead(session: Session, contact_id: int, property_id: int) -> Lead | None:
    """An open lead, or one from an earlier import however old, so a sheet can be re-imported."""
    return session.exec(
        select(Lead)
        .join(PipelineStage)
        .where(
            Lead.contact_id == contact_id,
            Lead.property_id == property_id,
            PipelineStage.name.not_in(CLOSED_STAGES)
            | (Lead.source_platform == SourcePlatform.MANUAL_IMPORT),
        )
        .order_by(PipelineStage.name.in_(CLOSED_STAGES), Lead.last_activity_at.desc())
    ).first()


def _move_forward(
    session: Session, lead: Lead, stages: dict[str, PipelineStage], wanted: PipelineStage
) -> None:
    """The sheet can move a lead on, but never undoes work done in the CRM."""
    current = next(stage for stage in stages.values() if stage.id == lead.stage_id)
    if current.name in CLOSED_STAGES or wanted.position <= current.position:
        return
    lead.stage_id = wanted.id
    body = f"{current.name} to {wanted.name}, from the sheet"
    _add_to_timeline(
        session, lead, [(ActivityType.STAGE_CHANGE, ActivityActor.SYSTEM, utcnow(), body)]
    )
    audit.record(
        session,
        actor="amit",
        action="stage_changed",
        entity="lead",
        entity_id=lead.id,
        before={"stage": current.name},
        after={"stage": wanted.name},
    )


def _add_to_timeline(
    session: Session,
    lead: Lead,
    entries: list[tuple[ActivityType, ActivityActor, datetime, str]],
) -> None:
    """Skips anything already there from an earlier import."""
    saved = set(
        session.exec(select(Activity.type, Activity.body).where(Activity.lead_id == lead.id)).all()
    )
    for kind, by, at, body in entries:
        if (kind, body) in saved:
            continue
        saved.add((kind, body))
        lead.last_activity_at = max(lead.last_activity_at, at)
        session.add(
            Activity(
                lead_id=lead.id,
                property_id=lead.property_id,
                source_platform=SourcePlatform.MANUAL_IMPORT,
                type=kind,
                by=by,
                at=at,
                body=body,
            )
        )
    session.flush()
