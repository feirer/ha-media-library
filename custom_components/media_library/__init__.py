"""Media Library integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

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
            region=entry.options.get(CONF_REGION, DEFAULT_REGION),
        ),
        "library_store": library_store,
    }
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a Media Library config entry."""
    hass.data[DOMAIN].pop(entry.entry_id, None)
    return True
