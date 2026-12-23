"""Public keys that let a site send leads, and the addresses each key works from."""

import re
import secrets
from urllib.parse import urlsplit

from sqlalchemy import any_, literal
from sqlmodel import Session, select

from app.config import LOCAL_HOSTS
from app.models import Property, SiteKey

HOST = re.compile(r"[a-z0-9]([a-z0-9.-]*[a-z0-9])?")


def new_public_key(site: Property) -> str:
    """Starts with the site's name, so a key found in a page is easy to recognise."""
    return f"{site.slug}_{secrets.token_hex(8)}"


def clean_origin(text: str) -> str:
    """'https://Example.com/contact' becomes 'https://example.com'."""
    text = text.strip().lower()
    url = urlsplit(text if "://" in text else f"https://{text}")
    try:
        host, port = url.hostname or "", url.port
    except ValueError:
        host, port = "", None
    local = host in LOCAL_HOSTS
    if not HOST.fullmatch(host) or not (local or "." in host):
        raise ValueError(f"{text} is not a web address.")
    if url.scheme != "https" and not (local and url.scheme == "http"):
        raise ValueError(f"{text} must start with https://")
    default = {"https": 443, "http": 80}[url.scheme]
    return f"{url.scheme}://{host}" + (f":{port}" if port and port != default else "")


def clean_origins(text: str) -> list[str]:
    """One address per line. Order kept, repeats dropped."""
    found = [clean_origin(line) for line in text.splitlines() if line.strip()]
    if not found:
        raise ValueError("Add at least one address.")
    return list(dict.fromkeys(found))


def find_site(session: Session, public_key: str, origin: str) -> Property | None:
    """The site a request is for, if its key is live and it comes from an allowed address."""
    return session.exec(
        select(Property)
        .join(SiteKey)
        .where(
            SiteKey.public_key == public_key,
            SiteKey.active,
            literal(origin) == any_(SiteKey.allowed_origins),
            Property.active,
        )
    ).first()


def origin_is_known(session: Session, origin: str) -> bool:
    """For the browser's preflight check, which doesn't say which key it will use."""
    query = select(SiteKey.id).where(
        SiteKey.active, literal(origin) == any_(SiteKey.allowed_origins)
    )
    return session.exec(query).first() is not None
