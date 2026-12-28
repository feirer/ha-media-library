"""Tell people when a title or season they wait for starts streaming on their services, or a series has a new season."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.components.frontend.storage import async_user_store
from homeassistant.components.mobile_app.util import get_notify_service
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .const import CONF_NOTIFY, CONF_NOTIFY_SEASONS, EVENT_AVAILABLE, PANEL_URL
from .services import service_label
from .storage import LibraryStore
from .tmdb import TmdbClient, TmdbError

_LOGGER = logging.getLogger(__name__)

_TEXTS = {
    "de": {
        "service_title": "Jetzt bei {services}",
        "service_message": "„{title}“ läuft jetzt bei {services}.",
        "service_many": "{count} Titel laufen jetzt bei deinen Diensten",
        "some_seasons": "{title} (Staffel {seasons})",
        "season_title": "Neue Staffel: {title}",
        "season_message": "Staffel {season} ist erschienen.",
        "season_where": " Die Serie läuft bei {services}.",
        "season_many": "{count} Serien mit neuer Staffel",
        "season_line": "{title}: Staffel {season}",
        "reminder_title": "Erinnerung: {title}",
        "reminder_message": "Du wolltest an diesen Titel erinnert werden.",
    },
    "en": {
        "service_title": "Now on {services}",
        "service_message": "“{title}” is now on {services}.",
        "service_many": "{count} titles are now on your services",
        "some_seasons": "{title} (season {seasons})",
        "season_title": "New season: {title}",
        "season_message": "Season {season} is out.",
        "season_where": " The series is on {services}.",
        "season_many": "{count} series with a new season",
        "season_line": "{title}: Season {season}",
        "reminder_title": "Reminder: {title}",
        "reminder_message": "You wanted to be reminded of this title.",
    },
}


async def async_texts(hass: HomeAssistant, user_id: str) -> dict[str, str]:
    """Return the texts in the language of the user's profile."""
    profile = (await async_user_store(hass, user_id)).data.get("language") or {}
    language = (profile.get("language") or hass.config.language).split("-")[0]
    return _TEXTS.get(language, _TEXTS["en"])


def _latest_season(title: dict[str, Any]) -> int:
    """Return the number of the newest season that is out."""
    today = dt_util.now().date().isoformat()
    return max((s["season_number"] for s in title.get("seasons", []) if s.get("air_date") and s["air_date"] <= today), default=0)


async def async_check_titles(hass: HomeAssistant, tmdb: TmdbClient, store: LibraryStore, options: dict[str, Any]) -> None:
    """Compare today's services and seasons with the last check and announce what is new."""
    wanted, followed = store.get_watchlists(), store.get_followed_series()
    # Other settings give other results; that is not news, so start over silently.
    # "free" marks checks that include free services, which older versions left out.
    settings = [tmdb.region, "free", *sorted(tmdb.services)]
    last = store.last_check
    known = last["titles"] if last.get("settings") == settings else {}
    known_seasons = last.get("seasons", {})
    known_offers = last.get("season_services", {}) if last.get("settings") == settings else {}
    keys = list(dict.fromkeys([*wanted, *followed]))
    titles = await asyncio.gather(*(tmdb.async_basics(*key, fresh=True) for key in keys), return_exceptions=True)
    offers = await asyncio.gather(*(
        _season_services(tmdb, ref, title) for ref, title in zip(keys, titles, strict=True)
    ))
    season_services: dict[str, dict[str, list[str]]] = {}
    current: dict[str, list[str]] = {}
    seasons: dict[str, int] = {}
    streaming: dict[str, list[dict[str, Any]]] = {}
    new_seasons: dict[str, list[dict[str, Any]]] = {}
    for ref, title, by_season in zip(keys, titles, offers, strict=True):
        media_type, tmdb_id = ref
        key = f"{media_type}:{tmdb_id}"
        before = known_offers.get(key, {})
        if media_type == "tv":
            season_services[key] = before if by_season is None else by_season
        if isinstance(title, TmdbError):
            if key in known and ref in wanted:
                current[key] = known[key]
            if key in known_seasons and ref in followed:
                seasons[key] = known_seasons[key]
            continue
        if isinstance(title, BaseException):
            raise title
        news = {
            "media_type": media_type,
            "tmdb_id": tmdb_id,
            "title": title.get("title") or title.get("name"),
            "services": [service_label(name) for name in title["services"]],
            "url": f"/{PANEL_URL}/{media_type}/{tmdb_id}",
        }
        if ref in wanted:
            current[key] = title["services"]
            # shortcut: a title that starts streaming between saving it and the next check is not
            # announced, store its services when saving if that is ever missed
            if title["services"] and known.get(key) == []:
                for user_id in wanted[ref]:
                    streaming.setdefault(user_id, []).append(news)
        # A season that was not out before is announced as a new season instead.
        if arrived := [n for n, names in (by_season or {}).items() if names and before.get(n) == []]:
            for user_id in {*wanted.get(ref, []), *followed.get(ref, {})}:
                missing = store.missing_seasons(user_id, tmdb_id, [int(n) for n in arrived])
                if missing and news not in streaming.get(user_id, []):
                    names = dict.fromkeys(name for n in missing for name in by_season[str(n)])
                    streaming.setdefault(user_id, []).append(
                        {**news, "seasons": missing, "services": [service_label(name) for name in names]}
                    )
        if ref in followed:
            latest = _latest_season(title)
            # Never lower, so a date TMDB corrects back and forth is announced once.
            seasons[key] = max(latest, known_seasons.get(key, 0))
            if key in known_seasons and latest > known_seasons[key]:
                for user_id, seen in followed[ref].items():
                    if latest not in seen:
                        new_seasons.setdefault(user_id, []).append({**news, "season": latest})
    # Saved before sending, so a failing phone does not repeat the message every day.
    await store.async_save_check({"settings": settings, "titles": current, "seasons": seasons, "season_services": season_services})
    if options.get(CONF_NOTIFY, True):
        for user_id, items in streaming.items():
            if await is_active(hass, user_id):
                for item in items:
                    hass.bus.async_fire(EVENT_AVAILABLE, {"user_id": user_id, **item})
                await _announce_streaming(hass, user_id, items)
    if options.get(CONF_NOTIFY_SEASONS, True):
        for user_id, items in new_seasons.items():
            if await is_active(hass, user_id):
                await _announce_seasons(hass, user_id, items)


async def _season_services(tmdb: TmdbClient, ref: tuple[str, int], title: Any) -> dict[str, list[str]] | None:
    """Return the user's services by season, or None if TMDB does not answer."""
    if ref[0] != "tv" or isinstance(title, BaseException):
        return None
    try:
        # Keys as JSON stores them, so they compare with the last check.
        return {str(n): offer["services"] for n, offer in (await tmdb.async_season_offers(ref[1], fresh=True)).items()}
    except TmdbError:
        return None


async def is_active(hass: HomeAssistant, user_id: str) -> bool:
    user = await hass.auth.async_get_user(user_id)
    return bool(user and user.is_active)


async def _announce_streaming(hass: HomeAssistant, user_id: str, items: list[dict[str, Any]]) -> None:
    texts = await async_texts(hass, user_id)
    items = [
        {**item, "title": texts["some_seasons"].format(title=item["title"], seasons=", ".join(map(str, item["seasons"])))}
        if "seasons" in item else item for item in items
    ]
    if len(items) == 1:
        values = {"title": items[0]["title"], "services": ", ".join(items[0]["services"])}
        title, message, url = texts["service_title"].format(**values), texts["service_message"].format(**values), items[0]["url"]
    else:
        title, url = texts["service_many"].format(count=len(items)), f"/{PANEL_URL}/library"
        message = "\n".join(f"{item['title']}: {', '.join(item['services'])}" for item in items)
    await _async_notify(hass, user_id, title, message, url, "media_library")


async def _announce_seasons(hass: HomeAssistant, user_id: str, items: list[dict[str, Any]]) -> None:
    texts = await async_texts(hass, user_id)
    if len(items) == 1:
        item = items[0]
        title, url = texts["season_title"].format(title=item["title"]), item["url"]
        message = texts["season_message"].format(season=item["season"])
        if item["services"]:
            message += texts["season_where"].format(services=", ".join(item["services"]))
    else:
        title, url = texts["season_many"].format(count=len(items)), f"/{PANEL_URL}/library/watched"
        message = "\n".join(texts["season_line"].format(title=i["title"], season=i["season"]) for i in items)
    await _async_notify(hass, user_id, title, message, url, "media_library_seasons")


async def _async_notify(hass: HomeAssistant, user_id: str, title: str, message: str, url: str, tag: str) -> None:
    """Send one message to the user's phones, or show it in Home Assistant if there are none."""
    if not await async_push(hass, user_id, title, message, url, tag):
        persistent_notification.async_create(hass, message, title)


async def async_push(hass: HomeAssistant, user_id: str, title: str, message: str, url: str, tag: str) -> bool:
    """Send one message to every phone the user is signed in on and return whether one of them got it."""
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
                "data": {"url": url, "clickAction": url, "tag": tag},
            }, blocking=True)
            sent = True
        except HomeAssistantError as err:
            _LOGGER.warning("Could not notify %s: %s", service, err)
    return sent
