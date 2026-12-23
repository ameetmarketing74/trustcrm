"""The sheet here is made up, but has the same headings and quirks as the real ones."""

import csv
import io
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlmodel import select

from app.models import (
    Activity,
    ActivityType,
    AuditLog,
    Contact,
    ImportFile,
    Lead,
    Market,
    PipelineStage,
    Property,
    PropertyType,
    SourcePlatform,
)
from app.services import sheet_import
from app.services.contacts import first_email, first_phone
from tests.conftest import csrf_from
from tests.test_auth import log_in

IST = ZoneInfo("Asia/Kolkata")
HEADERS = [
    "Clinic",
    "Status",
    "Area",
    "Main phone",
    "WhatsApp",
    "Book button goes to WhatsApp?",
    "Public email",
    "Outreach status",
    "Notes",
    "First message (draft, you send it)",
    "Send on WhatsApp (tap: opens your WhatsApp with the message filled in)",
    "Sent on",
    "Resonse",
]


def row(name, status="Not sent", main="", whatsapp="", email="", notes="", sent="", reply=""):
    return [name, status, "Area 1", main, whatsapp, "Yes", email, "Sent", notes, "Hello", "Tap"] + [
        sent,
        reply,
    ]


ROWS = [
    row(
        "Clinic A",
        "Sent",
        "04 000 0001",
        "+971 50 000 0001 (also +971 50 000 0009)",
        sent="1 Dec 2026",
    ),
    row("Clinic B", "Replied", "#ERROR!", "+971 50 000 0002", sent="1 Dec 2026", reply="Call me"),
    row("Clinic C", "Bounced", email="C@example.com (reception)", sent="1 Dec 2026"),
    row("Clinic D", "Not sent", "04 000 0004", "Not found (no number given)", notes="Try later"),
    row("Clinic E", "Paused"),
    row(""),
]


def to_csv(rows, headers=HEADERS) -> bytes:
    out = io.StringIO()
    csv.writer(out).writerows([headers, *rows])
    return out.getvalue().encode("utf-8-sig")


@pytest.fixture
def offer(session) -> Property:
    found = Property(
        name="Test offer", slug="test-offer", type=PropertyType.OFFER, market="AE", currency="AED"
    )
    session.add(found)
    session.commit()
    return found


def make_file(session, offer, rows, headers=HEADERS, market=Market.AE) -> ImportFile:
    names, cells = sheet_import.read_csv(to_csv(rows, headers))
    file = ImportFile(
        filename="t.csv",
        property_id=offer.id,
        market=market,
        headers=names,
        rows=cells,
        mapping=sheet_import.guess_mapping(names),
    )
    session.add(file)
    session.commit()
    return file


def bring_in(session, offer, rows, **options) -> ImportFile:
    file = make_file(session, offer, rows, **options)
    sheet_import.run(session, file.id, IST)
    return file


def leads(session) -> dict[str, tuple[Lead, str]]:
    session.expire_all()
    found = session.exec(
        select(Contact, Lead, PipelineStage.name)
        .join(Lead, Lead.contact_id == Contact.id)
        .join(PipelineStage, PipelineStage.id == Lead.stage_id)
    ).all()
    return {contact.company: (lead, stage) for contact, lead, stage in found}


def timeline(session, lead) -> list[tuple[ActivityType, str]]:
    query = select(Activity).where(Activity.lead_id == lead.id).order_by(Activity.id)
    return [(item.type, item.body) for item in session.exec(query).all()]


def test_guesses_the_columns_of_the_real_sheets():
    fields = sheet_import.guess_mapping(HEADERS)["fields"]
    assert {name: HEADERS[i] for name, i in fields.items()} == {
        "company": "Clinic",
        "whatsapp": "WhatsApp",
        "phone": "Main phone",
        "email": "Public email",
        "status": "Status",
        "sent_on": "Sent on",
        "message": "First message (draft, you send it)",
        "response": "Resonse",
        "notes": "Notes",
    }
    uk = ["Business", "Status", "Mobile (WhatsApp not confirmed)", "Outreach status"]
    guess = sheet_import.guess_mapping([*uk, "Send by email (tap: opens your email)"])
    assert guess == {"fields": {"company": 0, "whatsapp": 2, "status": 1}, "channel": "email"}


def test_every_row_becomes_a_lead_at_the_right_stage(session, offer):
    file = bring_in(session, offer, ROWS)
    found = leads(session)
    assert {name: stage for name, (_lead, stage) in found.items()} == {
        "Clinic A": "Contacted",
        "Clinic B": "Replied",
        "Clinic C": "Lost",
        "Clinic D": "New",
        "Clinic E": "New",
    }
    assert all(
        lead.source_platform == SourcePlatform.MANUAL_IMPORT and lead.property_id == offer.id
        for lead, _stage in found.values()
    )
    session.refresh(file)
    assert (file.new_leads, file.matched_leads, file.skipped_rows) == (5, 0, 1)
    assert file.rows is None  # People's details aren't kept twice.
    assert found["Clinic A"][0].raw_payload["row"]["Area"] == "Area 1"
    assert session.exec(select(AuditLog.action)).all() == ["leads_imported"]


def test_messy_phones_and_emails(session, offer):
    bring_in(session, offer, ROWS)
    people = {c.company: (c.phone, c.email) for c in session.exec(select(Contact)).all()}
    assert people == {
        "Clinic A": ("+971500000001", None),
        "Clinic B": ("+971500000002", None),
        "Clinic C": (None, "c@example.com"),
        "Clinic D": ("+97140000004", None),
        "Clinic E": (None, None),
    }


def test_history_goes_on_the_timeline(session, offer):
    bring_in(session, offer, ROWS)
    found = leads(session)
    assert timeline(session, found["Clinic A"][0]) == [
        (ActivityType.WA_OUT, "Hello"),
        (
            ActivityType.NOTE,
            "Phone numbers in the sheet: +971 50 000 0001 (also +971 50 000 0009); 04 000 0001",
        ),
    ]
    assert (ActivityType.WA_IN, "Reply, from the sheet: Call me") in timeline(
        session, found["Clinic B"][0]
    )
    assert (ActivityType.NOTE, "The message bounced.") in timeline(session, found["Clinic C"][0])
    assert (ActivityType.NOTE, "Try later") in timeline(session, found["Clinic D"][0])
    sent = session.exec(select(Activity).where(Activity.type == ActivityType.WA_OUT)).first()
    assert sent.at.astimezone(IST).date().isoformat() == "2026-12-01"


def test_importing_again_adds_nothing(session, offer):
    bring_in(session, offer, ROWS)
    before = len(session.exec(select(Activity)).all())
    # Long after the 7 days that website forms use.
    for lead, _stage in leads(session).values():
        lead.last_activity_at -= timedelta(days=60)
    session.commit()
    again = bring_in(session, offer, ROWS)
    session.refresh(again)
    assert (again.new_leads, again.matched_leads) == (0, 5)
    assert len(leads(session)) == 5
    assert len(session.exec(select(Activity)).all()) == before


@pytest.mark.parametrize(
    ("in_crm", "in_sheet", "expected"),
    [
        ("New", "Sent", "Contacted"),
        ("Contacted", "Bounced", "Lost"),
        ("Demo", "Sent", "Demo"),
        ("Won", "Bounced", "Won"),
        ("Lost", "Replied", "Lost"),
    ],
)
def test_a_newer_sheet_only_moves_leads_forward(session, offer, in_crm, in_sheet, expected):
    bring_in(session, offer, [row("Clinic A", "Not sent", "04 000 0001")])
    lead, _stage = leads(session)["Clinic A"]
    stage = session.exec(select(PipelineStage).where(PipelineStage.name == in_crm)).one()
    lead.stage_id = stage.id
    session.commit()
    bring_in(session, offer, [row("Clinic A", in_sheet, "04 000 0001")])
    assert leads(session)["Clinic A"][1] == expected
    moved = "stage_changed" in session.exec(select(AuditLog.action)).all()
    assert moved == (in_crm != expected)


def test_two_rows_with_one_phone_are_one_lead(session, offer):
    file = make_file(session, offer, [row("A", main="04 000 0001"), row("B", main="040000001")])
    result = sheet_import.preview(session, file, IST)
    assert [item.outcome for item in result.rows] == ["new", "matched"]


def test_preview_saves_nothing_and_explains_problems(session, offer):
    file = make_file(session, offer, [*ROWS, row("Clinic F", "Sent", "04 000 0006", sent="soon")])
    result = sheet_import.preview(session, file, IST)
    assert session.exec(select(Contact)).all() == []
    assert result.stages == {"Contacted": 2, "Replied": 1, "Lost": 1, "New": 2}
    assert [(item.number, text) for item, text in result.warnings] == [
        (6, "No phone or email could be read."),
        (6, "Status “Paused” isn't known, so the stage is New."),
        (7, "No name, phone or email, so this row is skipped."),
        (8, "“Sent on” date “soon” couldn't be read."),
    ]


def test_running_twice_imports_once(session, offer):
    file = bring_in(session, offer, ROWS)
    sheet_import.run(session, file.id, IST)
    assert session.exec(select(AuditLog.action)).all() == ["leads_imported"]


def test_uk_numbers_without_a_country_code(session, offer):
    rows = [["Plumber", "07900 000001"]]
    bring_in(session, offer, rows, headers=["Business", "Mobile"], market=Market.UK)
    assert session.exec(select(Contact.phone)).one() == "+447900000001"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("+971 50 000 0001 (also +971 50 000 0009)", "+971500000001"),
        ("(Main branch) 04 000 0001", "+97140000001"),
        ("Not found (no number given)", None),
        ("", None),
    ],
)
def test_first_phone(text, expected):
    assert first_phone(text, Market.AE) == expected


def test_first_email():
    assert first_email("Write to Info@Example.com.") == "info@example.com"
    assert first_email("ask at reception") is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("23 Dec 2026", "2026-12-23"),
        ("3/4/2026", "2026-04-03"),
        ("2026-04-03", "2026-04-03"),
        ("Dec", None),
        ("1/1/0026", None),
    ],
)
def test_dates_put_the_day_first(text, expected):
    found = sheet_import.parse_day(text, IST)
    assert (found and found.date().isoformat()) == expected


def test_csv_reading():
    headers, rows = sheet_import.read_csv(b'Name,\n"A, B",x,y\n,,\n')
    assert headers == ["Name", "Column 2", "Column 3"]
    assert rows == [["A, B", "x", "y"]]
    assert sheet_import.read_csv("Name\nCaf\xe9".encode("cp1252"))[1] == [["Caf\xe9"]]


@pytest.mark.parametrize(
    "data", [b"", b"Name\n", b"PK\x03\x04\0", b"n\n" * 5002, b"x" * (sheet_import.MAX_BYTES + 1)]
)
def test_bad_files_are_explained(data):
    with pytest.raises(sheet_import.BadFile):
        sheet_import.read_csv(data)


def test_old_drafts_are_deleted(session, offer):
    old, new = make_file(session, offer, ROWS), make_file(session, offer, ROWS)
    old.created_at = datetime.now(IST) - timedelta(days=2)
    session.commit()
    sheet_import.delete_old_drafts(session)
    session.commit()
    assert session.exec(select(ImportFile.id)).all() == [new.id]


# --- The three pages ---


@pytest.fixture
def signed_in(client, admin, offer):
    log_in(client)
    return client


def upload(client, offer, data=None, **changes):
    token = csrf_from(client.get("/settings/import").text)
    form = {"csrf_token": token, "property_id": offer.id, "market": "AE"} | changes
    content = to_csv(ROWS) if data is None else data
    return client.post("/settings/import", data=form, files={"file": ("sheet.csv", content)})


def test_upload_match_preview_import(signed_in, session, offer):
    path = upload(signed_in, offer).headers["location"]
    page = signed_in.get(path).text
    assert '<option value="0" selected>Clinic (such as: Clinic A)</option>' in page

    fields = sheet_import.guess_mapping(HEADERS)["fields"]
    mapping = {"csrf_token": csrf_from(page), "channel": "whatsapp"} | fields
    response = signed_in.post(path, data=mapping)
    assert response.headers["location"] == f"{path}/preview"
    page = signed_in.get(f"{path}/preview").text
    assert "5 new leads for Test offer" in page
    assert session.exec(select(Lead)).all() == []

    done = signed_in.post(f"{path}/run", data={"csrf_token": csrf_from(page)})
    assert done.headers["location"] == path
    assert "Import finished" in signed_in.get(path).text
    assert signed_in.get(f"{path}/preview").headers["location"] == path
    assert "sheet.csv" in signed_in.get("/settings/import").text
    inbox = signed_in.get("/leads?source=manual_import").text
    assert "<td>Clinic A</td>" in inbox and "5 leads" in inbox
    assert "None given" in inbox and "See the message" not in inbox


@pytest.mark.parametrize(
    "change", [{"data": b"PK\0"}, {"property_id": 0}, {"market": "Mars"}, {"data": b""}]
)
def test_bad_uploads_are_explained(signed_in, session, offer, change):
    response = upload(signed_in, offer, **change)
    assert response.status_code == 422
    assert 'role="alert"' in response.text
    assert session.exec(select(ImportFile)).all() == []


@pytest.mark.parametrize("fields", [{"email": 6}, {"company": 0, "name": 0}, {"company": 99}])
def test_bad_mappings_are_explained(signed_in, offer, fields):
    path = upload(signed_in, offer).headers["location"]
    token = csrf_from(signed_in.get(path).text)
    assert signed_in.post(path, data={"csrf_token": token, **fields}).status_code == 422


@pytest.mark.parametrize("path", ["", "/1", "/1/run"])
def test_import_forms_need_a_csrf_token(signed_in, path):
    assert signed_in.post(f"/settings/import{path}").status_code == 403


def test_import_needs_a_login(client, admin):
    assert client.get("/settings/import").headers["location"] == "/login"
