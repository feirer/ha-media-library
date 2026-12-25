"""Media Library integration."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .api import async_register_views
from .const import CONF_REGION, CONF_TMDB_API_KEY, DEFAULT_REGION, DOMAIN
from .storage import LibraryStore
from .tmdb import TmdbClient


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Media Library from a config entry."""
    library_store = LibraryStore(hass)
    await library_store.async_load()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        "tmdb": TmdbClient(
            hass,
            api_key=entry.data[CONF_TMDB_API_KEY],
            region=entry.data.get(CONF_REGION, DEFAULT_REGION),
        ),
        "library_store": library_store,
    }
    # Routes outlive the entry; registering the card twice makes a reload fail.
    if not hass.data[DOMAIN].get("_views_registered"):
        card_path = Path(__file__).parent / "frontend" / "media-library-card.js"
        await hass.http.async_register_static_paths(
            [StaticPathConfig("/media_library/media-library-card.js", str(card_path), cache_headers=False)]
        )
    async_register_views(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a configured entry."""
    hass.data[DOMAIN].pop(entry.entry_id, None)
    return True
