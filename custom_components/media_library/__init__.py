"""WatchDB integration."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from random import randrange

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_time_change, async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration
from homeassistant.util import dt as dt_util

from .actions import async_register_actions
from .api import async_register_views
from .const import (
    CONF_LANGUAGE,
    CONF_NOTIFY,
    CONF_NOTIFY_SEASONS,
    CONF_NOTIFY_TIME,
    CONF_PRICES_ENABLED,
    CONF_PRICES_KEY,
    CONF_REGION,
    CONF_SERVICES,
    CONF_TMDB_API_KEY,
    CONF_VOD_DAYS,
    CONF_VOD_ENABLED,
    CONF_VOD_TOKEN,
    CONF_VOD_URL,
    DEFAULT_LANGUAGE,
    DEFAULT_NOTIFY_TIME,
    DEFAULT_REGION,
    DEFAULT_SERVICES,
    DEFAULT_VOD_DAYS,
    DOMAIN,
    PANEL_URL,
)
from .prices import PriceClient
from .reminders import Reminders
from .restart import async_waiting_version
from .storage import LibraryStore
from .tmdb import TmdbClient
from .vod_tracker import VodTracker
from .watcher import async_check_titles

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the actions, which do not depend on the entry being loaded."""
    async_register_actions(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up WatchDB from a config entry."""
    if entry.title == "Media Library":  # its name before 0.10.0
        hass.config_entries.async_update_entry(entry, title="WatchDB")
    settings = {**entry.data, **entry.options}
    language = settings.get(CONF_LANGUAGE, DEFAULT_LANGUAGE)
    library_store = LibraryStore(hass)
    await library_store.async_load()
    tmdb = TmdbClient(
        hass,
        api_key=entry.data[CONF_TMDB_API_KEY],
        region=settings.get(CONF_REGION, DEFAULT_REGION),
        services=settings.get(CONF_SERVICES) or list(DEFAULT_SERVICES),
        language=language,
    )
    reminders = Reminders(hass)
    await reminders.async_load()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        "tmdb": tmdb,
        "settings": settings,
        "library_store": library_store,
        "reminders": reminders,
        "prices": PriceClient(
            hass, key=settings[CONF_PRICES_KEY], region=settings.get(CONF_REGION, DEFAULT_REGION)
        ) if settings.get(CONF_PRICES_ENABLED) else None,
        "vod_tracker": VodTracker(
            hass, url=settings[CONF_VOD_URL], token=settings[CONF_VOD_TOKEN],
            days=settings.get(CONF_VOD_DAYS, DEFAULT_VOD_DAYS),
        ) if settings.get(CONF_VOD_ENABLED) else None,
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
        sidebar_title="WatchDB",
        sidebar_icon="media-library:popcorn",
        module_url=f"{static_url}/panel.js",
    )
    # Loaded on every page: the symbol for the sidebar, and the card without adding a resource by hand.
    card_url = f"{static_url}/loader.js"
    frontend.add_extra_js_url(hass, card_url)
    entry.async_on_unload(lambda: frontend.remove_extra_js_url(hass, card_url))
    if settings.get(CONF_NOTIFY, True) or settings.get(CONF_NOTIFY_SEASONS, True):

        async def check(_now: datetime) -> None:
            await async_check_titles(hass, tmdb, library_store, settings)

        time = dt_util.parse_time(settings.get(CONF_NOTIFY_TIME, DEFAULT_NOTIFY_TIME))
        # The random second keeps installations from asking TMDB all at once.
        entry.async_on_unload(
            async_track_time_change(hass, check, hour=time.hour, minute=time.minute, second=randrange(60))
        )

    @callback
    def start_reminders(_hass: HomeAssistant) -> None:
        reminders.start()

    # Overdue reminders need the phones, which are there once everything has started.
    entry.async_on_unload(async_at_started(hass, start_reminders))
    entry.async_on_unload(reminders.stop)

    async def check_version(_now: datetime) -> None:
        await async_waiting_version(hass)

    entry.async_on_unload(async_track_time_interval(hass, check_version, timedelta(minutes=5), cancel_on_shutdown=True))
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
