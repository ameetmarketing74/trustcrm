"""Fixed lists. These are Postgres enums, never free text."""

from enum import StrEnum

from sqlalchemy import Enum


class SourcePlatform(StrEnum):
    """Where a lead or number came from (docs/architecture.md section 1)."""

    WEBSITE_FORM = "website_form"
    WHATSAPP = "whatsapp"
    META_ADS = "meta_ads"
    GOOGLE_ADS = "google_ads"
    GOOGLE_SEARCH = "google_search"
    PLAY_STORE = "play_store"
    ADMOB = "admob"
    ADSENSE = "adsense"
    EMAIL = "email"
    MANUAL_IMPORT = "manual_import"

    @property
    def label(self) -> str:
        return SOURCE_LABELS[self]


SOURCE_LABELS = {
    SourcePlatform.WEBSITE_FORM: "Website form",
    SourcePlatform.WHATSAPP: "WhatsApp",
    SourcePlatform.META_ADS: "Meta Ads",
    SourcePlatform.GOOGLE_ADS: "Google Ads",
    SourcePlatform.GOOGLE_SEARCH: "Google Search",
    SourcePlatform.PLAY_STORE: "Play Store",
    SourcePlatform.ADMOB: "AdMob",
    SourcePlatform.ADSENSE: "AdSense",
    SourcePlatform.EMAIL: "Email",
    SourcePlatform.MANUAL_IMPORT: "Manual import",
}


class PropertyType(StrEnum):
    WEBSITE = "website"
    APP = "app"
    OFFER = "offer"


class Market(StrEnum):
    IN = "IN"
    AE = "AE"
    UK = "UK"
    US = "US"
    OTHER = "other"


class ActivityType(StrEnum):
    FORM = "form"
    WA_IN = "wa_in"
    WA_OUT = "wa_out"
    EMAIL = "email"
    CALL = "call"
    NOTE = "note"
    STAGE_CHANGE = "stage_change"


class ActivityActor(StrEnum):
    BOT = "bot"
    AMIT = "amit"
    SYSTEM = "system"


class EventType(StrEnum):
    PAGE_VIEW = "page_view"
    APP_OPEN = "app_open"
    FORM_SUBMIT = "form_submit"
    WA_CLICK = "wa_click"


def pg_enum(enum_class: type[StrEnum], name: str) -> Enum:
    """A Postgres enum that stores the values above, not the Python names."""
    return Enum(enum_class, name=name, values_callable=lambda e: [m.value for m in e])


SOURCE_PLATFORM = pg_enum(SourcePlatform, "source_platform")
PROPERTY_TYPE = pg_enum(PropertyType, "property_type")
MARKET = pg_enum(Market, "market")
ACTIVITY_TYPE = pg_enum(ActivityType, "activity_type")
ACTIVITY_ACTOR = pg_enum(ActivityActor, "activity_actor")
EVENT_TYPE = pg_enum(EventType, "event_type")
