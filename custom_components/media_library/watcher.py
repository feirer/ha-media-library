"""Tell people when a title on their watchlist starts streaming on one of their services."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.components.frontend.storage import async_user_store
from homeassistant.components.mobile_app.util import get_notify_service
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .const import EVENT_AVAILABLE, PANEL_URL
from .services import service_label
from .storage import LibraryStore
from .tmdb import TmdbClient, TmdbError

_LOGGER = logging.getLogger(__name__)

_TEXTS = {
    "de": (
        "Jetzt bei {services}",
        "„{title}“ von deiner Merkliste läuft jetzt bei {services}.",
        "{count} gemerkte Titel laufen jetzt",
    ),
    "en": (
        "Now on {services}",
        "“{title}” from your watchlist is now on {services}.",
        "{count} titles from your watchlist are now streaming",
    ),
}


async def _async_texts(hass: HomeAssistant, user_id: str) -> tuple[str, str, str]:
    """Return the texts in the language of the user's profile."""
    profile = (await async_user_store(hass, user_id)).data.get("language") or {}
    language = (profile.get("language") or hass.config.language).split("-")[0]
    return _TEXTS.get(language, _TEXTS["en"])


async def async_check_watchlists(hass: HomeAssistant, tmdb: TmdbClient, store: LibraryStore) -> None:
    """Compare today's services with the last check and announce titles that had none before."""
    wanted = store.get_watchlists()
    # Other settings give other results; that is not news, so start over silently.
    # "free" marks checks that include free services, which older versions left out.
    settings = [tmdb.region, "free", *sorted(tmdb.services)]
    last = store.last_check
    known = last["titles"] if last.get("settings") == settings else {}
    titles = await asyncio.gather(
        *(tmdb.async_basics(*key, fresh=True) for key in wanted), return_exceptions=True
    )
    current: dict[str, list[str]] = {}
    news: dict[str, list[dict[str, Any]]] = {}
    for (media_type, tmdb_id), title in zip(wanted, titles, strict=True):
        key = f"{media_type}:{tmdb_id}"
        if isinstance(title, TmdbError):
            if key in known:
                current[key] = known[key]
            continue
        if isinstance(title, BaseException):
            raise title
        current[key] = title["services"]
        # shortcut: a title that starts streaming between saving it and the next check is not
        # announced, store its services when saving if that is ever missed
        if title["services"] and known.get(key) == []:
            for user_id in wanted[media_type, tmdb_id]:
                news.setdefault(user_id, []).append({
                    "media_type": media_type,
                    "tmdb_id": tmdb_id,
                    "title": title.get("title") or title.get("name"),
                    "services": [service_label(name) for name in title["services"]],
                    "url": f"/{PANEL_URL}/{media_type}/{tmdb_id}",
                })
    # Saved before sending, so a failing phone does not repeat the message every day.
    await store.async_save_check({"settings": settings, "titles": current})
    for user_id, items in news.items():
        user = await hass.auth.async_get_user(user_id)
        if user and user.is_active:
            for item in items:
                hass.bus.async_fire(EVENT_AVAILABLE, {"user_id": user_id, **item})
            await _async_notify(hass, user_id, items)


async def _async_notify(hass: HomeAssistant, user_id: str, items: list[dict[str, Any]]) -> None:
    """Send one message to the user's phones, or show it in Home Assistant if there are none."""
    one_title, one_message, many_title = await _async_texts(hass, user_id)
    if len(items) == 1:
        item = items[0]
        services = ", ".join(item["services"])
        title, url = one_title.format(services=services), item["url"]
        message = one_message.format(title=item["title"], services=services)
    else:
        title, url = many_title.format(count=len(items)), f"/{PANEL_URL}/library"
        message = "\n".join(f"{item['title']}: {', '.join(item['services'])}" for item in items)
    sent = False
    for entry in hass.config_entries.async_loaded_entries("mobile_app"):
        if entry.data.get("user_id") != user_id or not (
            service := get_notify_service(hass, entry.data["webhook_id"])
        ):
            continue
        try:
            await hass.services.async_call("notify", service, {
                "title": title,
                "message": message,
                # iOS opens "url", Android "clickAction".
                "data": {"url": url, "clickAction": url, "tag": "media_library"},
            }, blocking=True)
            sent = True
        except HomeAssistantError as err:
            _LOGGER.warning("Could not notify %s: %s", service, err)
    if not sent:
        persistent_notification.async_create(hass, message, title)
