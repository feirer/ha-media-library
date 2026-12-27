"""Actions for automations and assistants: find titles, read a library, save titles and leave tips."""

from __future__ import annotations

import asyncio
from typing import Any

import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError, Unauthorized
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.util import dt as dt_util

from .const import CONF_TV_LIBRARY, CONF_TV_USER, DOMAIN
from .services import service_label
from .tmdb import TmdbError

_SEARCH_RESULTS = 10
_PERSON = {vol.Optional("person"): cv.entity_domain("person")}
_LISTS = {
    "watchlist": lambda item: item["watchlist"],
    "watched": lambda item: item["watched"] or item["seasons"],
    "tips": lambda item: item.get("tip") and not item["watched"],
}


def _data(hass: HomeAssistant) -> dict[str, Any]:
    data = next((v for k, v in hass.data.get(DOMAIN, {}).items() if k != "_views_registered"), None)
    if data is None:
        raise ServiceValidationError("WatchDB is not set up or not loaded")
    return data


async def _user_id(call: ServiceCall) -> str:
    """Return whose library is meant: the given person's, or that of the user who runs the action."""
    own = call.context.user_id
    if person := call.data.get("person"):
        state = call.hass.states.get(person)
        user_id = state and state.attributes.get("user_id")
        if not user_id:
            raise ServiceValidationError(f"{person} does not exist or has no Home Assistant user")
        # Automations have no user; people may only touch another library as administrators.
        if own and own != user_id:
            user = await call.hass.auth.async_get_user(own)
            if user is None or not user.is_admin:
                raise Unauthorized(context=call.context)
    elif not (user_id := own):
        raise ServiceValidationError("Choose a person, because no user runs this action")
    settings = _data(call.hass)["settings"]
    return settings.get(CONF_TV_LIBRARY) or user_id if user_id == settings.get(CONF_TV_USER) else user_id


async def _describe(hass: HomeAssistant, user_id: str, media_type: str, tmdb_id: int) -> dict[str, Any]:
    """Return what an assistant needs to talk about a title."""
    data = _data(hass)
    title = await data["tmdb"].async_basics(media_type, tmdb_id)
    flags = data["library_store"].get_item(user_id, media_type, tmdb_id) or {}
    return {
        "media_type": media_type,
        "tmdb_id": tmdb_id,
        "title": title.get("title") or title.get("name"),
        "original_title": title.get("original_title") or title.get("original_name"),
        "year": (title.get("release_date") or title.get("first_air_date") or "")[:4],
        "genres": [genre["name"] for genre in title.get("genres", [])],
        "rating": title.get("vote_average"),
        "overview": title.get("overview"),
        "services": [service_label(name) for name in title["services"]],
        "watchlist": flags.get("watchlist", False),
        "watched": flags.get("watched", False),
        "user_rating": flags.get("rating"),
        "tip": flags.get("tip"),
    }


async def _describe_all(hass: HomeAssistant, user_id: str, keys: list[tuple[str, int]]) -> list[dict[str, Any]]:
    titles = await asyncio.gather(*(_describe(hass, user_id, *key) for key in keys), return_exceptions=True)
    for title in titles:
        if isinstance(title, BaseException) and not isinstance(title, TmdbError):
            raise title
    if titles and all(isinstance(title, TmdbError) for title in titles):
        raise HomeAssistantError(str(titles[0]))
    return [title for title in titles if isinstance(title, dict)]


async def _search(call: ServiceCall) -> dict[str, Any]:
    user_id = await _user_id(call)
    try:
        found = await _data(call.hass)["tmdb"].async_search(call.data["query"])
    except TmdbError as err:
        raise HomeAssistantError(str(err)) from err
    keys = [(item["media_type"], item["id"]) for item in found[:_SEARCH_RESULTS]]
    return {"titles": await _describe_all(call.hass, user_id, keys)}


async def _get_titles(call: ServiceCall) -> dict[str, Any]:
    user_id, wanted = await _user_id(call), _LISTS[call.data["list"]]
    items = [item for item in _data(call.hass)["library_store"].get_items(user_id) if wanted(item)]
    return {"titles": await _describe_all(call.hass, user_id, [(i["media_type"], i["tmdb_id"]) for i in items])}


async def _update_title(call: ServiceCall) -> dict[str, Any]:
    user_id, data = await _user_id(call), _data(call.hass)
    key = call.data["media_type"], call.data["tmdb_id"]
    try:
        # Fails for numbers that do not exist, before anything is saved.
        await data["tmdb"].async_basics(*key)
    except TmdbError as err:
        raise HomeAssistantError(str(err)) from err
    changes = {field: call.data[field] for field in ("watchlist", "watched") if field in call.data}
    if "tip" in call.data:
        text = call.data["tip"].strip()
        changes["tip"] = {"text": text, "from": call.data.get("tip_from"), "at": dt_util.utcnow().isoformat()} if text else None
    if not changes:
        raise ServiceValidationError("Nothing to change: give watchlist, watched or tip")
    await data["library_store"].async_save_item(user_id, *key, changes)
    return await _describe(call.hass, user_id, *key)


async def _vod_tracker(call: ServiceCall) -> dict[str, Any]:
    user_id, data = await _user_id(call), _data(call.hass)
    if not (tracker := data["vod_tracker"]):
        raise ServiceValidationError("VOD Tracker is turned off in the options of WatchDB")
    return await tracker.async_run(
        data["tmdb"], data["library_store"], user_id, write=call.service == "vod_tracker_sync"
    )


@callback
def async_register_actions(hass: HomeAssistant) -> None:
    """Register the actions; they stay available while the integration reloads."""
    hass.services.async_register(DOMAIN, "search", _search, vol.Schema({
        vol.Required("query"): vol.All(cv.string, vol.Length(min=2)), **_PERSON,
    }), SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN, "get_titles", _get_titles, vol.Schema({
        vol.Required("list"): vol.In(_LISTS), **_PERSON,
    }), SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN, "update_title", _update_title, vol.Schema({
        vol.Required("media_type"): vol.In(["movie", "tv"]),
        vol.Required("tmdb_id"): cv.positive_int,
        vol.Optional("watchlist"): cv.boolean,
        vol.Optional("watched"): cv.boolean,
        vol.Optional("tip"): vol.All(cv.string, vol.Length(max=300)),
        vol.Optional("tip_from"): vol.All(cv.string, vol.Length(max=40)),
        **_PERSON,
    }), SupportsResponse.OPTIONAL)
    # Administrators only: the history covers everyone who uses the tracked accounts.
    for name, response in (
        ("vod_tracker_preview", SupportsResponse.ONLY), ("vod_tracker_sync", SupportsResponse.OPTIONAL)
    ):
        async_register_admin_service(hass, DOMAIN, name, _vod_tracker, vol.Schema(_PERSON), response)
