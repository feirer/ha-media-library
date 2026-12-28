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

from .const import CONF_TV_LIBRARY, CONF_TV_USER, DOMAIN, OWNERSHIP_LABELS
from .services import service_label
from .storage import empty_flags
from .tmdb import TmdbError, TmdbNotFoundError, aired_seasons

_SEARCH_RESULTS = 10
_PERSON = {vol.Optional("person"): cv.entity_domain("person")}
_TITLE = {vol.Required("media_type"): vol.In(["movie", "tv"]), vol.Required("tmdb_id"): cv.positive_int}
_REASON = vol.All(cv.string, vol.Length(max=300))
_NAME = vol.All(cv.string, vol.Length(max=40))
_SEASONS = vol.All(cv.ensure_list, [cv.positive_int])
_LISTS = {
    "watchlist": lambda item: item["watchlist"],
    "watched": lambda item: item["watched"] or item["seasons"],
    "owned": lambda item: item["ownership"],
    "tips": lambda item: item.get("tip") and not item["watched"],
}


def _ownership(value: Any) -> str:
    """Accept the short name of an ownership or its label."""
    wanted = cv.string(value).strip().casefold()
    for name, label in OWNERSHIP_LABELS.items():
        if wanted in (name, label.casefold()):
            return name
    raise vol.Invalid(f"unknown ownership, use one of: {', '.join(OWNERSHIP_LABELS)}")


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
        "notify": flags.get("notify", False),
        "seasons_watched": flags.get("seasons", []),
        "ownership": [OWNERSHIP_LABELS[name] for name in flags.get("ownership", [])],
        "ownership_seasons": {OWNERSHIP_LABELS[name]: seasons for name, seasons in flags.get("ownership_seasons", {}).items()},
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


async def _known_title(call: ServiceCall) -> dict[str, Any]:
    """Return the title an action is about; fails for numbers that do not exist, before anything is saved."""
    media_type, tmdb_id = call.data["media_type"], call.data["tmdb_id"]
    try:
        return await _data(call.hass)["tmdb"].async_basics(media_type, tmdb_id)
    except TmdbNotFoundError:
        kind = "movie" if media_type == "movie" else "series"
        raise ServiceValidationError(f"TMDB has no {kind} with the number {tmdb_id}; find it with media_library.search") from None
    except TmdbError as err:
        raise HomeAssistantError(str(err)) from err


def _tip(flags: dict[str, Any], text: str, source: str | None) -> dict[str, Any] | None:
    """Return the tip to save; the same tip again keeps its date."""
    old, new = flags.get("tip"), {"text": text.strip(), "from": source}
    if not new["text"]:
        return None
    return old if old and {**old, **new} == old else {**new, "at": dt_util.utcnow().isoformat()}


def _check_released(seasons: set[int], aired: set[int]) -> None:
    if unknown := seasons - aired:
        raise ServiceValidationError(
            f"Not a released season: {', '.join(map(str, sorted(unknown)))}. Released: {', '.join(map(str, sorted(aired))) or 'none'}"
        )


def _ownership_changes(data: dict[str, Any], title: dict[str, Any], flags: dict[str, Any]) -> dict[str, Any]:
    """Return how a title is owned; with seasons given, only those are added or taken away."""
    owned = set(flags["ownership"])
    parts = {kind: set(seasons) for kind, seasons in flags["ownership_seasons"].items()}
    aired, given = set(aired_seasons(title)), set(data.get("ownership_seasons", []))
    _check_released(given, aired)
    for kind in data.get("ownership_add", []):
        if not given:
            parts.pop(kind, None)
        elif kind not in owned or kind in parts:
            # Owning the whole series already includes the season.
            parts[kind] = parts.get(kind, set()) | given
        owned.add(kind)
    for kind in owned.intersection(data.get("ownership_remove", [])):
        left = parts.get(kind, aired) - given if given else set()
        if not left:
            owned.discard(kind)
            parts.pop(kind, None)
        elif kind in parts or left != aired:
            parts[kind] = left
    return {"ownership": sorted(owned), "ownership_seasons": {kind: sorted(seasons) for kind, seasons in parts.items()}}


def _season_changes(data: dict[str, Any], title: dict[str, Any], flags: dict[str, Any]) -> dict[str, Any]:
    """Return the ticked seasons and whether that makes a series watched, by the same rules as on the page."""
    aired = set(aired_seasons(title))
    if "watched" in data:
        # Nothing to do if it is already so; ticked seasons would be lost otherwise.
        return {} if data["watched"] == flags["watched"] else {"seasons": sorted(aired) if data["watched"] else []}
    if not (add := set(data.get("seasons_add", []))) | (remove := set(data.get("seasons_remove", []))):
        return {}
    _check_released(add | remove, aired)
    ticked = set(flags["seasons"]) or (aired if flags["watched"] else set())
    seasons = (ticked | add) - remove
    return {"seasons": sorted(seasons), "watched": aired <= seasons if remove else flags["watched"] or aired <= seasons}


async def _update_title(call: ServiceCall) -> dict[str, Any]:
    user_id, store, data = await _user_id(call), _data(call.hass)["library_store"], call.data
    if not data.keys() - {"media_type", "tmdb_id", "tip_from", "person"}:
        raise ServiceValidationError("Nothing to change: give at least one of watchlist, watched, notify, seasons, ownership or tip")
    for field in ("seasons", "ownership"):
        if both := set(data.get(f"{field}_add", [])) & set(data.get(f"{field}_remove", [])):
            raise ServiceValidationError(f"{field}: cannot add and remove at once: {', '.join(map(str, sorted(both)))}")
    by_season = "seasons_add" in data or "seasons_remove" in data
    if "ownership_seasons" in data and not data.keys() & {"ownership_add", "ownership_remove"}:
        raise ServiceValidationError("ownership_seasons needs ownership_add or ownership_remove")
    if (by_season or "ownership_seasons" in data) and data["media_type"] == "movie":
        raise ServiceValidationError("Only series have seasons")
    if by_season and "watched" in data:
        raise ServiceValidationError("Give either watched for the whole series or single seasons")
    key = data["media_type"], data["tmdb_id"]
    title = await _known_title(call)
    before = empty_flags() | (store.get_item(user_id, *key) or {})
    changes = {field: data[field] for field in ("watchlist", "watched", "notify") if field in data}
    if key[0] == "tv":
        changes |= _season_changes(data, title, before)
    if "ownership_add" in data or "ownership_remove" in data:
        changes |= _ownership_changes(data, title, before)
    if "tip" in data:
        changes["tip"] = _tip(before, data["tip"], data.get("tip_from"))
    return await _save(call, user_id, key, before, changes)


async def _save(
    call: ServiceCall, user_id: str, key: tuple[str, int], before: dict[str, Any], changes: dict[str, Any]
) -> dict[str, Any]:
    """Save what differs and return the title with the names of the changed fields."""
    changes = {field: value for field, value in changes.items() if before.get(field) != value}
    if changes:
        await _data(call.hass)["library_store"].async_save_item(user_id, *key, changes)
    return {**await _describe(call.hass, user_id, *key), "changed": sorted(changes)}


async def _recommendation(call: ServiceCall) -> dict[str, Any]:
    """Leave or remove the tip of a title; the watchlist stays as it is."""
    user_id, key = await _user_id(call), (call.data["media_type"], call.data["tmdb_id"])
    await _known_title(call)
    before = empty_flags() | (_data(call.hass)["library_store"].get_item(user_id, *key) or {})
    return await _save(call, user_id, key, before, {
        "tip": _tip(before, call.data.get("reason", ""), call.data.get("from"))
    })


async def _add_reminder(call: ServiceCall) -> dict[str, Any]:
    user_id, data = await _user_id(call), call.data
    if dt_util.as_utc(data["remind_at"]) <= dt_util.utcnow():
        raise ServiceValidationError("remind_at has to be in the future")
    title = await _known_title(call)
    return await _data(call.hass)["reminders"].async_add(
        user_id, data["media_type"], data["tmdb_id"], title.get("title") or title.get("name"), data["remind_at"],
        data.get("note", "").strip(),
    )


async def _list_reminders(call: ServiceCall) -> dict[str, Any]:
    user_id = await _user_id(call)
    return {"reminders": _data(call.hass)["reminders"].get(user_id, completed=call.data["include_completed"])}


async def _finish_reminder(call: ServiceCall) -> dict[str, Any]:
    reminder = await _data(call.hass)["reminders"].async_finish(
        await _user_id(call), call.data["reminder_id"], remove=call.service == "remove_reminder"
    )
    if reminder is None:
        raise ServiceValidationError("This person has no such reminder; media_library.list_reminders returns the ids")
    return reminder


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
        **_TITLE,
        vol.Optional("watchlist"): cv.boolean,
        vol.Optional("watched"): cv.boolean,
        vol.Optional("notify"): cv.boolean,
        vol.Optional("seasons_add"): _SEASONS,
        vol.Optional("seasons_remove"): _SEASONS,
        vol.Optional("ownership_add"): vol.All(cv.ensure_list, [_ownership]),
        vol.Optional("ownership_remove"): vol.All(cv.ensure_list, [_ownership]),
        vol.Optional("ownership_seasons"): vol.All(_SEASONS, vol.Length(min=1)),
        vol.Optional("tip"): _REASON,
        vol.Optional("tip_from"): _NAME,
        **_PERSON,
    }), SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "add_recommendation", _recommendation, vol.Schema({
        **_TITLE, vol.Required("reason"): vol.All(_REASON, vol.Strip, vol.Length(min=1)), vol.Optional("from"): _NAME, **_PERSON,
    }), SupportsResponse.OPTIONAL)
    hass.services.async_register(
        DOMAIN, "remove_recommendation", _recommendation, vol.Schema({**_TITLE, **_PERSON}), SupportsResponse.OPTIONAL
    )
    hass.services.async_register(DOMAIN, "add_reminder", _add_reminder, vol.Schema({
        **_TITLE, vol.Required("remind_at"): cv.datetime, vol.Optional("note"): _REASON, **_PERSON,
    }), SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "list_reminders", _list_reminders, vol.Schema({
        vol.Optional("include_completed", default=False): cv.boolean, **_PERSON,
    }), SupportsResponse.ONLY)
    for name in ("remove_reminder", "complete_reminder"):
        hass.services.async_register(DOMAIN, name, _finish_reminder, vol.Schema({
            vol.Required("reminder_id"): cv.string, **_PERSON,
        }), SupportsResponse.OPTIONAL)
    # Administrators only: the history covers everyone who uses the tracked accounts.
    for name, response in (
        ("vod_tracker_preview", SupportsResponse.ONLY), ("vod_tracker_sync", SupportsResponse.OPTIONAL)
    ):
        async_register_admin_service(hass, DOMAIN, name, _vod_tracker, vol.Schema(_PERSON), response)
