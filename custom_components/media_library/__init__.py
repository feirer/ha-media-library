"""Media Library integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_REGION, CONF_TMDB_API_KEY, DEFAULT_REGION, DOMAIN
from .tmdb import TmdbClient


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Media Library from a config entry."""
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = TmdbClient(
        hass,
        api_key=entry.data[CONF_TMDB_API_KEY],
        region=entry.options.get(CONF_REGION, DEFAULT_REGION),
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a Media Library config entry."""
    hass.data[DOMAIN].pop(entry.entry_id, None)
    return True
