"""Constants for WatchDB."""

from typing import Final

DOMAIN: Final = "media_library"
CONF_TMDB_API_KEY: Final = "tmdb_api_key"
CONF_REGION: Final = "region"
CONF_SERVICES: Final = "services"
CONF_TVS: Final = "tvs"
CONF_NOTIFY: Final = "notify"
CONF_NOTIFY_SEASONS: Final = "notify_seasons"
CONF_MOVIE_NIGHT: Final = "movie_night"
CONF_NOTIFY_TIME: Final = "notify_time"
CONF_LANGUAGE: Final = "language"
CONF_DEFAULT_TV: Final = "default_tv"
CONF_LG_APPS: Final = "lg_apps"
CONF_ANDROID_LINKS: Final = "android_links"
CONF_TV_USER: Final = "tv_user"
CONF_TV_LIBRARY: Final = "tv_library"
CONF_VOD_ENABLED: Final = "vod_enabled"
CONF_VOD_URL: Final = "vod_url"
CONF_VOD_TOKEN: Final = "vod_token"
CONF_VOD_DAYS: Final = "vod_days"
DEFAULT_VOD_DAYS: Final = 30
CONF_PRICES_ENABLED: Final = "prices_enabled"
CONF_PRICES_KEY: Final = "prices_key"
EVENT_AVAILABLE: Final = "media_library_available"
EVENT_REMINDER: Final = "media_library_reminder"
DEFAULT_REGION: Final = "AT"
# For entries from before the language could be chosen.
DEFAULT_LANGUAGE: Final = "de"
DEFAULT_NOTIFY_TIME: Final = "17:00:00"
TMDB_API_BASE: Final = "https://api.themoviedb.org/3"
OWNERSHIP: Final = ("blu_ray", "amazon_digital", "other")
# What actions return and also accept in place of the short name.
OWNERSHIP_LABELS: Final = {
    "blu_ray": "Blu-ray", "amazon_digital": "Amazon Prime Video – digital gekauft", "other": "Sonstiges",
}
# Not "media-library": that is a likely address for a dashboard built around the older card.
PANEL_URL: Final = "film-serien"
# By TMDB provider name: the name people know, the app on LG webOS, and the link that opens the app on
# Android TV according to the documentation of Home Assistant's Android TV Remote.
KNOWN_SERVICES: Final[dict[str, dict[str, str]]] = {
    "Netflix": {"lg": "Netflix", "link": "netflix://"},
    "Amazon Prime Video": {"label": "Prime Video", "lg": "Prime Video", "link": "https://app.primevideo.com"},
    "Disney Plus": {"label": "Disney+", "lg": "Disney+", "link": "https://www.disneyplus.com"},
    "Paramount Plus": {"label": "Paramount+"},
    "Plex": {"link": "plex://"},
    "YouTube": {"link": "https://www.youtube.com"},
    "YouTube Premium": {"lg": "YouTube", "link": "https://www.youtube.com"},
}
# Links that open one title on Android TV: the service's id at Movie of the Night, the only form of link that is
# passed on, and what to add. Anything else falls back to the link above.
TITLE_LINKS: Final[dict[str, tuple[str, str, str]]] = {
    # Without source=30 the Netflix app ignores the title, says the documentation of Android TV Remote.
    "Netflix": ("netflix", r"https://www\.netflix\.com/title/\d+", "?source=30"),
    "Amazon Prime Video": ("prime", r"https://app\.primevideo\.com/detail\?gti=amzn1\.dv\.gti\.[0-9a-f-]+", ""),
    "Disney Plus": ("disney", r"https://www\.disneyplus\.com/browse/entity-[0-9a-f-]+", ""),
}
DEFAULT_SERVICES: Final = ("Netflix", "Amazon Prime Video", "Disney Plus")
# Languages offered for titles and descriptions; TMDB has more.
LANGUAGES: Final = ["cs", "de", "en", "es", "fr", "hr", "hu", "it", "nl", "pl", "pt", "sk", "sl", "tr"]
TV_PLATFORMS: Final = ("webostv", "androidtv_remote")
