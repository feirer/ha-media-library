"""Constants for Media Library."""

from typing import Final

DOMAIN: Final = "media_library"
CONF_TMDB_API_KEY: Final = "tmdb_api_key"
CONF_REGION: Final = "region"
CONF_SERVICES: Final = "services"
CONF_TVS: Final = "tvs"
DEFAULT_REGION: Final = "AT"
TMDB_API_BASE: Final = "https://api.themoviedb.org/3"
OWNERSHIP: Final = ("blu_ray", "amazon_digital", "other")
PANEL_URL: Final = "media-library"
# TMDB provider name -> app name in the LG webOS source list
SERVICES: Final = {
    "Netflix": "Netflix",
    "Amazon Prime Video": "Prime Video",
    "Disney Plus": "Disney+",
}
