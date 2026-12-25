"""Authenticated API for the Media Library card."""

from __future__ import annotations

import asyncio
from typing import Any

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .tmdb import TmdbError


def _entry_data(hass: HomeAssistant) -> dict[str, Any]:
    """Return the configured primary library."""
    entries = hass.data.get(DOMAIN, {})
    for key, value in entries.items():
        if key != "_views_registered":
            return value
    raise web.HTTPServiceUnavailable(text="Media Library is not configured")


def _user_id(request: web.Request) -> str:
    """Return the authenticated Home Assistant user id."""
    user = request.get("hass_user")
    if user is None:
        raise web.HTTPUnauthorized()
    return user.id


def _summary(item: dict[str, Any], flags: dict[str, Any] | None = None) -> dict[str, Any]:
    """Keep the browser payload small and stable."""
    media_type = item.get("media_type") or ("tv" if "name" in item else "movie")
    return {
        "id": item.get("id"),
        "media_type": media_type,
        "title": item.get("title") or item.get("name"),
        "original_title": item.get("original_title") or item.get("original_name"),
        "overview": item.get("overview", ""),
        "poster_path": item.get("poster_path"),
        "backdrop_path": item.get("backdrop_path"),
        "date": item.get("release_date") or item.get("first_air_date"),
        "vote_average": item.get("vote_average"),
        "flags": flags or {"watchlist": False, "watched": False, "ownership": None},
    }


class MediaLibrarySearchView(HomeAssistantView):
    """Combined TMDB movie and TV search."""

    url = "/api/media_library/search"
    name = "api:media_library:search"
    requires_auth = True

    async def get(self, request: web.Request) -> web.Response:
        query = request.query.get("q", "").strip()
        if len(query) < 2:
            return self.json({"results": []})
        try:
            page = max(1, int(request.query.get("page", "1")))
        except ValueError:
            raise web.HTTPBadRequest(text="page must be a number")
        data = _entry_data(request.app["hass"])
        try:
            results = await data["tmdb"].async_search(query, page=page)
        except TmdbError as err:
            raise web.HTTPBadGateway(text=str(err)) from err
        store = data["library_store"]
        user_id = _user_id(request)
        return self.json({"results": [_summary(item, store.get_item(user_id, item["media_type"], item["id"])) for item in results]})


class MediaLibraryItemView(HomeAssistantView):
    """Read and update personal flags for one title."""

    url = "/api/media_library/item/{media_type}/{tmdb_id}"
    name = "api:media_library:item"
    requires_auth = True

    async def get(self, request: web.Request, media_type: str, tmdb_id: str) -> web.Response:
        if media_type not in {"movie", "tv"}:
            raise web.HTTPBadRequest(text="Unknown media type")
        try:
            item_id = int(tmdb_id)
        except ValueError:
            raise web.HTTPBadRequest(text="tmdb_id must be a number")
        data = _entry_data(request.app["hass"])
        try:
            details = await data["tmdb"].async_details(media_type, item_id)
        except TmdbError as err:
            raise web.HTTPBadGateway(text=str(err)) from err
        flags = data["library_store"].get_item(_user_id(request), media_type, item_id)
        result = _summary(details, flags)
        result.update({
            "genres": [genre["name"] for genre in details.get("genres", [])],
            "runtime": details.get("runtime") or details.get("episode_run_time", [None])[0],
            "tagline": details.get("tagline"),
            "cast": [{"id": person["id"], "name": person["name"], "character": person.get("character"), "profile_path": person.get("profile_path")} for person in details.get("credits", {}).get("cast", [])[:12]],
            "collection": details.get("belongs_to_collection"),
            "providers": details.get("watch/providers", {}).get("results", {}).get(data["tmdb"].region, {}),
            "recommendations": [_summary(item) for item in details.get("recommendations", {}).get("results", [])[:12]],
            "similar": [_summary(item) for item in details.get("similar", {}).get("results", [])[:12]],
        })
        return self.json(result)

    async def post(self, request: web.Request, media_type: str, tmdb_id: str) -> web.Response:
        if media_type not in {"movie", "tv"}:
            raise web.HTTPBadRequest(text="Unknown media type")
        try:
            item_id = int(tmdb_id)
            body = await request.json()
        except (ValueError, TypeError):
            raise web.HTTPBadRequest(text="Invalid request body")
        ownership = body.get("ownership")
        if ownership not in {None, "blu_ray", "amazon_digital", "other"}:
            raise web.HTTPBadRequest(text="Unknown ownership value")
        flags = await _entry_data(request.app["hass"])["library_store"].async_save_item(
            _user_id(request), media_type, item_id,
            watchlist=body.get("watchlist"), watched=body.get("watched"), ownership=ownership,
            set_ownership="ownership" in body,
        )
        return self.json(flags)


class MediaLibraryItemsView(HomeAssistantView):
    """List the current user's locally stored titles."""

    url = "/api/media_library/items"
    name = "api:media_library:items"
    requires_auth = True

    async def get(self, request: web.Request) -> web.Response:
        data = _entry_data(request.app["hass"])
        saved_items = data["library_store"].get_items(_user_id(request))

        async def hydrate(saved: dict[str, Any]) -> dict[str, Any]:
            try:
                details = await data["tmdb"].async_details(saved["media_type"], saved["tmdb_id"])
            except (TmdbError, ValueError):
                return {
                    "id": saved["tmdb_id"], "media_type": saved["media_type"],
                    "title": "Nicht verfügbar", "flags": saved,
                }
            return _summary(details, saved)

        items = await asyncio.gather(*(hydrate(item) for item in saved_items))
        return self.json({"items": items})


def async_register_views(hass: HomeAssistant) -> None:
    """Register API endpoints exactly once."""
    if hass.data.setdefault(DOMAIN, {}).get("_views_registered"):
        return
    hass.http.register_view(MediaLibrarySearchView)
    hass.http.register_view(MediaLibraryItemView)
    hass.http.register_view(MediaLibraryItemsView)
    hass.data[DOMAIN]["_views_registered"] = True
