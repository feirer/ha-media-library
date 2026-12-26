"""Constants for Media Library."""

from typing import Final

DOMAIN: Final = "media_library"
CONF_TMDB_API_KEY: Final = "tmdb_api_key"
CONF_REGION: Final = "region"
CONF_SERVICES: Final = "services"
CONF_TVS: Final = "tvs"
CONF_NOTIFY: Final = "notify"
CONF_TV_USER: Final = "tv_user"
CONF_TV_LIBRARY: Final = "tv_library"
EVENT_AVAILABLE: Final = "media_library_available"
DEFAULT_REGION: Final = "AT"
TMDB_API_BASE: Final = "https://api.themoviedb.org/3"
OWNERSHIP: Final = ("blu_ray", "amazon_digital", "other")
# Not "media-library": that is a likely address for a dashboard built around the older card.
PANEL_URL: Final = "film-serien"
# TMDB provider name -> app name in the LG webOS source list
SERVICES: Final = {
    "Netflix": "Netflix",
    "Amazon Prime Video": "Prime Video",
    "Disney Plus": "Disney+",
}
# Links that open the app on Android TV, from the documentation of Home Assistant's Android TV Remote.
ANDROID_TV_LINKS: Final = {
    "Netflix": "netflix://",
    "Amazon Prime Video": "https://app.primevideo.com",
    "Disney Plus": "https://www.disneyplus.com",
}
TV_PLATFORMS: Final = ("webostv", "androidtv_remote")
