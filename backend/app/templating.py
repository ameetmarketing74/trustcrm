"""Jinja set-up and the side navigation."""

from datetime import datetime

from fastapi.templating import Jinja2Templates

from app.config import ADMIN_DIR, get_settings

# (label, path, icon in partials/icon.html, chunk that builds the page)
NAV = [
    ("Home", "/", "home", 9),
    ("Leads and pipeline", "/leads", "users", None),
    ("WhatsApp chats", "/whatsapp", "message", 6),
    ("Follow-ups", "/follow-ups", "clock", 5),
    ("Campaigns and ROI", "/campaigns", "megaphone", 7),
    ("Clients and projects", "/clients", "briefcase", 8),
    ("Money", "/money", "wallet", 8),
    ("Analytics", "/analytics", "chart", 11),
    ("Settings", "/settings", "settings", None),
]

templates = Jinja2Templates(directory=ADMIN_DIR / "templates")
templates.env.globals["nav"] = NAV


def local_time(moment: datetime) -> str:
    """Stored in UTC, shown in Indian time: '23 Dec, 17:05', with the year if it isn't this one."""
    tz = get_settings().tz
    local = moment.astimezone(tz)
    year = "" if local.year == datetime.now(tz).year else f" {local.year}"
    return f"{local.day} {local:%b}{year}, {local:%H:%M}"


templates.env.filters["local_time"] = local_time
