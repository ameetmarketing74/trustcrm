"""Jinja set-up and the side navigation."""

from fastapi.templating import Jinja2Templates

from app.config import ADMIN_DIR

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
    ("Settings", "/settings", "settings", 2),
]

templates = Jinja2Templates(directory=ADMIN_DIR / "templates")
templates.env.globals["nav"] = NAV
