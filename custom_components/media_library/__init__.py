"""Media Library integration."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from random import randrange

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_track_time_change
from homeassistant.loader import async_get_integration

from .api import async_register_views
from .const import (
    CONF_NOTIFY,
    CONF_REGION,
    CONF_SERVICES,
    CONF_TMDB_API_KEY,
    CONF_TV_LIBRARY,
    CONF_TV_USER,
    CONF_TVS,
    DEFAULT_REGION,
    DOMAIN,
    PANEL_URL,
    SERVICES,
)
from .storage import LibraryStore
from .tmdb import TmdbClient
from .watcher import async_check_watchlists


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Media Library from a config entry."""
    settings = {**entry.data, **entry.options}
    library_store = LibraryStore(hass)
    await library_store.async_load()
    tmdb = TmdbClient(
        hass,
        api_key=entry.data[CONF_TMDB_API_KEY],
        region=settings.get(CONF_REGION, DEFAULT_REGION),
        services=settings.get(CONF_SERVICES) or list(SERVICES),
    )
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        "tmdb": tmdb,
        "tvs": settings.get(CONF_TVS, []),
        "tv_user": settings.get(CONF_TV_USER),
        "tv_library": settings.get(CONF_TV_LIBRARY),
        "library_store": library_store,
    }
    # The version is part of the path, so browsers never mix files of two versions.
    static_url = f"/media_library/{(await async_get_integration(hass, DOMAIN)).version}"
    # Routes outlive the entry; registering them twice makes a reload fail.
    if not hass.data[DOMAIN].get("_views_registered"):
        frontend_dir = Path(__file__).parent / "frontend"
        await hass.http.async_register_static_paths(
            [
                StaticPathConfig(
                    "/media_library/media-library-card.js",
                    str(frontend_dir / "media-library-card.js"),
                    cache_headers=False,
                ),
                StaticPathConfig("/media_library/tmdb.svg", str(frontend_dir / "tmdb.svg"), cache_headers=True),
                StaticPathConfig(static_url, str(frontend_dir), cache_headers=False),
            ]
        )
    async_register_views(hass)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name="media-library-panel",
        sidebar_title="Film & Serien",
        sidebar_icon="mdi:movie-open-outline",
        module_url=f"{static_url}/panel.js",
    )
    # The card is available on every dashboard without adding a resource by hand.
    card_url = f"{static_url}/loader.js"
    frontend.add_extra_js_url(hass, card_url)
    entry.async_on_unload(lambda: frontend.remove_extra_js_url(hass, card_url))
    if settings.get(CONF_NOTIFY, True):

        async def check(_now: datetime) -> None:
            await async_check_watchlists(hass, tmdb, library_store)

        # In time for the evening; the random minute keeps installations from asking TMDB all at once.
        entry.async_on_unload(
            async_track_time_change(hass, check, hour=17, minute=randrange(60), second=randrange(60))
        )
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Apply changed settings."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a configured entry."""
    frontend.async_remove_panel(hass, PANEL_URL)
    hass.data[DOMAIN].pop(entry.entry_id, None)
    return True
