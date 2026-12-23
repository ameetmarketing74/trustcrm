"""Works out where a visit or enquiry came from."""

from collections.abc import Mapping
from typing import Any

from app.models import SourcePlatform

UTM_FIELDS = ("utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term")
GOOGLE_CLICK_IDS = ("gclid", "gbraid", "wbraid")
TAG_FIELDS = (*UTM_FIELDS, *GOOGLE_CLICK_IDS, "fbclid")
TOUCH_FIELDS = (*TAG_FIELDS, "landing_page", "referrer", "at")
# "fb" and "ig" are what Meta's own {{site_source_name}} URL tag fills in.
META_SOURCES = {"meta", "facebook", "instagram", "fb", "ig"}
MAX_TAG_LENGTH = 500


def clean_text(value: Any, limit: int) -> str | None:
    """Trimmed text, cut to a limit. Long or odd values never lose a lead."""
    if value is None or isinstance(value, (dict, list)):
        return None
    return str(value).strip()[:limit].strip() or None


def clean_touch(value: Any) -> dict[str, str] | None:
    """Keeps only the fields we know from a first or last touch."""
    if not isinstance(value, dict):
        return None
    found = {name: clean_text(value.get(name), MAX_TAG_LENGTH) for name in TOUCH_FIELDS}
    return {name: text for name, text in found.items() if text} or None


def tags_from(payload: Mapping[str, Any], last_touch: dict[str, str] | None) -> dict[str, str]:
    """UTM tags and click ids: the ones sent with the form, else the last touch."""
    sent = {name: clean_text(payload.get(name), MAX_TAG_LENGTH) for name in TAG_FIELDS}
    sent = {name: text for name, text in sent.items() if text}
    return sent or {k: v for k, v in (last_touch or {}).items() if k in TAG_FIELDS}


def detect_source(tags: Mapping[str, str]) -> SourcePlatform:
    if any(tags.get(name) for name in GOOGLE_CLICK_IDS):
        return SourcePlatform.GOOGLE_ADS
    if tags.get("fbclid") or tags.get("utm_source", "").lower() in META_SOURCES:
        return SourcePlatform.META_ADS
    return SourcePlatform.WEBSITE_FORM
