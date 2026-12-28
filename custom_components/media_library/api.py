"""Authenticated API for the WatchDB page and card."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from datetime import date, timedelta
from hashlib import sha256
from typing import Any

import voluptuous as vol
from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util

from .const import (
    CONF_DEFAULT_TV,
    CONF_MOVIE_NIGHT,
    CONF_NOTIFY,
    CONF_TV_LIBRARY,
    CONF_TV_USER,
    CONF_TVS,
    DOMAIN,
    OWNERSHIP,
    TV_PLATFORMS,
)
from .prices import PriceError
from .services import service_info
from .restart import async_waiting_version
from .storage import RATINGS, empty_flags
from .tmdb import TmdbClient, TmdbError, aired_seasons
from .vod_tracker import VodTracker



def _time(value: Any) -> str:
    if not isinstance(value, str) or dt_util.parse_datetime(value) is None:
        raise vol.Invalid("not a time")
    return value


_CHANGES = vol.Schema(
    {
        vol.Optional("watchlist"): bool,
        vol.Optional("watched"): bool,
        vol.Optional("notify"): bool,
        vol.Optional("ownership"): vol.All([vol.In(OWNERSHIP)], lambda v: sorted(set(v))),
        vol.Optional("ownership_seasons"): {vol.In(OWNERSHIP): vol.All([vol.All(int, vol.Range(min=1))], lambda v: sorted(set(v)))},
        vol.Optional("seasons"): vol.All([vol.All(int, vol.Range(min=1))], lambda v: sorted(set(v))),
        # The page only dismisses a tip or takes that back; giving one is an action.
        vol.Optional("tip"): vol.Any(None, {
            vol.Required("text"): vol.All(str, vol.Length(min=1, max=300)),
            vol.Required("from"): vol.Any(None, vol.All(str, vol.Length(max=40))),
            vol.Required("at"): _time,
        }),
        # Only to take a change back, so the title returns to its old place in the list.
        **{vol.Optional(f"{field}_at"): vol.Any(None, _time) for field in ("watchlist", "watched", "ownership")},
        vol.Optional("rating"): vol.Any(None, vol.In(RATINGS)),
    }
)
_CHOICE = vol.Schema({vol.Required("titles"): vol.All([{
    vol.Required("media_type"): vol.In(["movie", "tv"]),
    vol.Required("tmdb_id"): vol.All(int, vol.Range(min=1)),
    vol.Required("take"): bool,
}], vol.Length(min=1))})
_LINK = vol.Schema(
    {
        vol.Required("provider"): str,
        vol.Required("media_type"): vol.In(["movie", "tv"]),
        vol.Required("name"): vol.All(str, vol.Length(min=1)),
        vol.Required("tmdb_id"): vol.Any(None, vol.All(int, vol.Range(min=1))),
    }
)
_ROW_LENGTH = 20
_SUGGESTIONS = 12
_NEW_DAYS = 120
# TMDB genres "News" and "Talk": guest appearances would bury the actual roles.
_GUEST_GENRES = {10763, 10767}


def _entry_data(hass: HomeAssistant) -> dict[str, Any]:
    """Return the configured primary library."""
    entries = hass.data.get(DOMAIN, {})
    for key, value in entries.items():
        if key != "_views_registered":
            return value
    raise web.HTTPServiceUnavailable(text="WatchDB is not configured")


def _is_tv_user(request: web.Request) -> bool:
    """Return whether the request comes from the user the TV is signed in as."""
    user = request.get("hass_user")
    if user is None:
        raise web.HTTPUnauthorized()
    return user.id == _entry_data(request.app["hass"])["settings"].get(CONF_TV_USER)


def _user_id(request: web.Request) -> str:
    """Return whose library to use: the user's own, or the one chosen for the TV."""
    library = _entry_data(request.app["hass"])["settings"].get(CONF_TV_LIBRARY) if _is_tv_user(request) else None
    return library or request["hass_user"].id


def _title_key(media_type: str, tmdb_id: str) -> tuple[str, int]:
    """Validate a title reference from the URL."""
    if media_type not in {"movie", "tv"}:
        raise web.HTTPBadRequest(text="Unknown media type")
    try:
        return media_type, int(tmdb_id)
    except ValueError:
        raise web.HTTPBadRequest(text="tmdb_id must be a number") from None


def _page(request: web.Request) -> int:
    try:
        return min(500, max(1, int(request.query.get("page", "1"))))
    except ValueError:
        raise web.HTTPBadRequest(text="page must be a number") from None


def _runtime(item: dict[str, Any]) -> int | None:
    return item.get("runtime") or next(iter(item.get("episode_run_time") or []), None)


def _summary(item: dict[str, Any], flags: dict[str, Any] | None = None) -> dict[str, Any]:
    """Keep the browser payload small and stable."""
    media_type = item.get("media_type") or ("tv" if "name" in item else "movie")
    result = {
        "id": item.get("id"),
        "media_type": media_type,
        "title": item.get("title") or item.get("name"),
        "original_title": item.get("original_title") or item.get("original_name"),
        "overview": item.get("overview", ""),
        "poster_path": item.get("poster_path"),
        "backdrop_path": item.get("backdrop_path"),
        "date": item.get("release_date") or item.get("first_air_date"),
        "vote_average": item.get("vote_average"),
        "genres": [genre["name"] for genre in item.get("genres", [])],
        "runtime": _runtime(item),
        "flags": flags or empty_flags(),
    }
    for field in ("services", "watch_link"):
        if field in item:
            result[field] = item[field]
    if "seasons" in item:
        result["season_count"] = len(aired_seasons(item))
    return result


def _trailer(videos: list[dict[str, Any]], language: str) -> str | None:
    """Return the YouTube id of the best trailer, the chosen language first."""
    trailers = [v for v in videos if v.get("site") == "YouTube" and v.get("type") == "Trailer"]
    trailers.sort(key=lambda v: (v.get("iso_639_1") != language, not v.get("official")))
    return trailers[0]["key"] if trailers else None


class _View(HomeAssistantView):
    """Shared access to the TMDB client and the user's flags."""

    requires_auth = True

    @staticmethod
    def tmdb(request: web.Request) -> TmdbClient:
        return _entry_data(request.app["hass"])["tmdb"]

    @staticmethod
    def summaries(request: web.Request, items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
        """Shorten titles and add the current user's flags."""
        store = _entry_data(request.app["hass"])["library_store"]
        user_id = _user_id(request)
        result = [_summary(item) for item in items]
        for item in result:
            item["flags"] = store.get_item(user_id, item["media_type"], item["id"]) or item["flags"]
        return result

    @classmethod
    async def saved(cls, request: web.Request) -> list[dict[str, Any]]:
        """Return the user's saved titles with catalogue data."""
        tmdb = cls.tmdb(request)

        async def hydrate(saved: dict[str, Any]) -> dict[str, Any]:
            try:
                return _summary(await tmdb.async_basics(saved["media_type"], saved["tmdb_id"]), saved)
            except TmdbError:
                return {
                    "id": saved["tmdb_id"], "media_type": saved["media_type"],
                    "title": f"TMDB {saved['tmdb_id']}", "services": [], "flags": saved,
                }

        items = _entry_data(request.app["hass"])["library_store"].get_items(_user_id(request))
        return await asyncio.gather(*(hydrate(item) for item in items))


class MediaLibraryConfigView(_View):
    """Settings the page needs: services, TVs and genres."""

    url = "/api/media_library/config"
    name = "api:media_library:config"

    async def get(self, request: web.Request) -> web.Response:
        hass = request.app["hass"]
        tmdb, settings = self.tmdb(request), _entry_data(hass)["settings"]
        try:
            genres = await asyncio.gather(tmdb.async_genres("movie"), tmdb.async_genres("tv"))
        except TmdbError:
            genres = ({}, {})
        return self.json({
            "services": [service_info(hass, settings, name) for name in tmdb.services],
            "tvs": tvs(hass, settings),
            "tv_user": _is_tv_user(request),
            "prices": bool(_entry_data(hass)["prices"]),
            "notify": settings.get(CONF_NOTIFY, True),
            "history": bool(_entry_data(hass)["vod_tracker"]) and request["hass_user"].is_admin,
            # Only administrators can restart.
            "waiting_version": await async_waiting_version(hass) if request["hass_user"].is_admin else None,
            "genres": {"movie": sorted(genres[0]), "tv": sorted(genres[1])},
        })


def tvs(hass: HomeAssistant, settings: dict[str, Any]) -> list[dict[str, str | None]]:
    """Return the chosen TVs, or every supported one, named after their room and the default first."""
    entities, devices, areas = er.async_get(hass), dr.async_get(hass), ar.async_get(hass)
    entity_ids = settings.get(CONF_TVS) or [
        entry.entity_id
        for entry in entities.entities.values()
        if entry.platform in TV_PLATFORMS and entry.domain == "media_player" and not entry.disabled_by
    ]
    result = []
    for entity_id in entity_ids:
        entry = entities.async_get(entity_id)
        device = devices.async_get(entry.device_id) if entry and entry.device_id else None
        area_id = (entry and entry.area_id) or (device and device.area_id)
        area = areas.async_get_area(area_id) if area_id else None
        state = hass.states.get(entity_id)
        name = state.name if state else entity_id
        if area:
            # A room can have two devices, such as a TV with a streaming stick.
            name = f"{area.name} · {name}" if any(tv["name"] == area.name for tv in result) else area.name
        scene = settings.get(CONF_MOVIE_NIGHT, {}).get(entity_id)
        result.append({
            "entity_id": entity_id, "name": name, "platform": entry.platform if entry else None,
            # A deleted scene must not leave a button that does nothing.
            "movie_night": scene if scene and hass.states.get(scene) else None,
        })
    return sorted(result, key=lambda tv: tv["entity_id"] != settings.get(CONF_DEFAULT_TV))


class MediaLibrarySearchView(_View):
    """Combined TMDB movie and TV search."""

    url = "/api/media_library/search"
    name = "api:media_library:search"

    async def get(self, request: web.Request) -> web.Response:
        query = request.query.get("q", "").strip()
        if len(query) < 2:
            return self.json({"results": []})
        try:
            results = await self.tmdb(request).async_search(query, page=_page(request))
        except TmdbError as err:
            raise web.HTTPBadGateway(text=str(err)) from err
        return self.json({"results": self.summaries(request, results)})


class MediaLibraryAvailabilityView(_View):
    """Services for titles from sources that do not include them, e.g. the search."""

    url = "/api/media_library/availability"
    name = "api:media_library:availability"

    async def get(self, request: web.Request) -> web.Response:
        ids = [part for part in request.query.get("ids", "").split(",") if part][:40]
        keys = [_title_key(*part.partition(":")[::2]) for part in ids]
        tmdb = self.tmdb(request)
        titles = await asyncio.gather(*(tmdb.async_basics(*key) for key in keys), return_exceptions=True)
        result = {}
        for (media_type, tmdb_id), title in zip(keys, titles, strict=True):
            if isinstance(title, dict):
                result[f"{media_type}:{tmdb_id}"] = title["services"]
            elif not isinstance(title, TmdbError):
                raise title
        return self.json(result)


class MediaLibraryDiscoverView(_View):
    """Titles of the user's services, filtered."""

    url = "/api/media_library/discover"
    name = "api:media_library:discover"

    async def get(self, request: web.Request) -> web.Response:
        query = request.query
        tmdb = self.tmdb(request)
        media_type = query.get("type", "all")
        sort = query.get("sort", "popular")
        services = [name for name in query.get("services", "").split(",") if name] or tmdb.services
        if media_type not in {"all", "movie", "tv"} or sort not in {"popular", "rating", "newest"}:
            raise web.HTTPBadRequest(text="Unknown type or sort order")
        if not set(services) <= set(tmdb.services):
            raise web.HTTPBadRequest(text="Unknown service")
        try:
            min_rating = float(query["min_rating"]) if query.get("min_rating") else None
            dates = [date.fromisoformat(query[k]) if query.get(k) else None for k in ("from", "to")]
        except ValueError:
            raise web.HTTPBadRequest(text="Invalid rating or date") from None
        today = dt_util.now().date()
        # "Newest" must not start with titles that are not out yet.
        date_to = min(dates[1] or today, today)
        try:
            result = await tmdb.async_discover(
                ["movie", "tv"] if media_type == "all" else [media_type],
                services,
                genre=query.get("genre") or None,
                date_from=dates[0].isoformat() if dates[0] else None,
                date_to=date_to.isoformat() if dates[1] or sort == "newest" else None,
                min_rating=min_rating,
                sort=sort,
                page=_page(request),
            )
        except TmdbError as err:
            raise web.HTTPBadGateway(text=str(err)) from err
        return self.json({"results": self.summaries(request, result["results"]), "more": result["more"]})


class MediaLibraryHomeView(_View):
    """Suggestions for tonight and the rows below them."""

    url = "/api/media_library/home"
    name = "api:media_library:home"

    async def get(self, request: web.Request) -> web.Response:
        tmdb = self.tmdb(request)
        saved = await self.saved(request)
        today = dt_util.now().date()

        def newest(field: str) -> list[dict[str, Any]]:
            return sorted(saved, key=lambda i: i["flags"][f"{field}_at"] or "", reverse=True)

        ready = [
            i for i in newest("watchlist")
            if i["flags"]["watchlist"] and not i["flags"]["watched"] and (i["services"] or i["flags"]["ownership"])
        ]
        tips = sorted(
            (i for i in saved if i["flags"].get("tip") and not i["flags"]["watched"] and not i["flags"]["watchlist"]),
            key=lambda i: i["flags"]["tip"]["at"], reverse=True,
        )
        last_seen = next((i for i in newest("watched") if i["flags"]["watched_at"]), None)

        async def similar() -> list[dict[str, Any]]:
            if not last_seen:
                return []
            return await tmdb.async_recommendations(last_seen["media_type"], last_seen["id"])

        rows = await asyncio.gather(
            _results(tmdb.async_discover(["movie", "tv"], tmdb.services)),
            _results(tmdb.async_discover(
                ["movie", "tv"], tmdb.services,
                date_from=(today - timedelta(days=_NEW_DAYS)).isoformat(), date_to=today.isoformat(),
            )),
            similar(),
            return_exceptions=True,
        )
        for row in rows:
            if isinstance(row, BaseException) and not isinstance(row, TmdbError):
                raise row
        if not saved and all(isinstance(row, TmdbError) for row in rows[:2]):
            raise web.HTTPBadGateway(text=str(rows[0]))
        popular, new, related = (
            [i for i in self.summaries(request, [] if isinstance(row, TmdbError) else row) if not i["flags"]["watched"]]
            for row in rows
        )
        suggestions = _daily(ready, _user_id(request), today)
        if not suggestions and popular:
            # Runtime and link are missing in lists, so complete the few titles that can be suggested.
            basics = await asyncio.gather(
                *(tmdb.async_basics(i["media_type"], i["id"]) for i in _daily(popular, _user_id(request), today)),
                return_exceptions=True,
            )
            suggestions = self.summaries(request, [b for b in basics if isinstance(b, dict)])
        return self.json({
            "date": today.isoformat(),
            "from_watchlist": bool(ready),
            "suggestions": suggestions,
            "rows": [
                {"id": row_id, "items": items[:_ROW_LENGTH]}
                for row_id, items in (
                    ("tips", tips), ("watchlist", ready), ("popular", popular), ("new", new), ("similar", related)
                )
                if items
            ],
            "last_seen": last_seen and last_seen["title"],
        })


async def _results(discover: Any) -> list[dict[str, Any]]:
    return (await discover)["results"]


def _daily(items: list[dict[str, Any]], user_id: str, today: date) -> list[dict[str, Any]]:
    """Return a few titles in an order that is random but fixed for the day."""

    def rank(item: dict[str, Any]) -> bytes:
        return sha256(f"{today}:{user_id}:{item['media_type']}:{item['id']}".encode()).digest()

    return sorted(items, key=rank)[:_SUGGESTIONS]


class MediaLibraryItemView(_View):
    """Read and update personal flags for one title."""

    url = "/api/media_library/item/{media_type}/{tmdb_id}"
    name = "api:media_library:item"

    async def get(self, request: web.Request, media_type: str, tmdb_id: str) -> web.Response:
        media_type, item_id = _title_key(media_type, tmdb_id)
        tmdb = self.tmdb(request)
        try:
            details = await tmdb.async_details(media_type, item_id)
        except TmdbError as err:
            raise web.HTTPBadGateway(text=str(err)) from err
        providers = details.get("watch/providers", {}).get("results", {}).get(tmdb.region, {})
        result = self.summaries(request, [{
            **details, "media_type": media_type,
            "services": tmdb.service_names(providers), "watch_link": providers.get("link"),
        }])[0]
        collection = details.get("belongs_to_collection")
        if collection:
            try:
                parts = (await tmdb.async_collection(collection["id"])).get("parts", [])
            except TmdbError:
                parts = []
            # Announced parts have no date yet and belong at the end.
            parts.sort(key=lambda part: part.get("release_date") or "9999")
            collection = {
                "id": collection["id"], "name": collection["name"],
                "parts": self.summaries(request, [{**part, "media_type": "movie"} for part in parts]),
            }
        related = [
            details.get(source, {}).get("results", []) for source in ("recommendations", "similar")
        ]
        result.update({
            "tagline": details.get("tagline"),
            "cast": [{"id": person["id"], "name": person["name"], "character": person.get("character"), "profile_path": person.get("profile_path")} for person in details.get("credits", {}).get("cast", [])[:12]],
            "makers": [person["name"] for person in details.get("created_by") or [
                person for person in details.get("credits", {}).get("crew", []) if person.get("job") == "Director"
            ]],
            "collection": collection,
            "seasons": [
                {"number": season["season_number"], "name": season.get("name"), "episodes": season.get("episode_count"), "date": season.get("air_date")}
                for season in details.get("seasons", [])
                if season["season_number"] > 0
            ],
            "trailer": _trailer(details.get("videos", {}).get("results", []), tmdb.language),
            "providers": providers,
            "offers": tmdb.offers(providers),
            "related": self.summaries(
                request, [{"media_type": media_type, **item} for item in (related[0] or related[1])[:_ROW_LENGTH]]
            ),
        })
        return self.json(result)

    async def post(self, request: web.Request, media_type: str, tmdb_id: str) -> web.Response:
        media_type, item_id = _title_key(media_type, tmdb_id)
        try:
            changes = _CHANGES(await request.json())
        except (ValueError, vol.Invalid):
            raise web.HTTPBadRequest(text="Invalid request body") from None
        store = _entry_data(request.app["hass"])["library_store"]
        return self.json(await store.async_save_item(_user_id(request), media_type, item_id, changes))


class MediaLibrarySeasonsView(_View):
    """Where each season of a series is available."""

    url = r"/api/media_library/seasons/{tmdb_id:\d+}"
    name = "api:media_library:seasons"

    async def get(self, request: web.Request, tmdb_id: str) -> web.Response:
        try:
            return self.json(await self.tmdb(request).async_season_offers(int(tmdb_id)))
        except TmdbError as err:
            raise web.HTTPBadGateway(text=str(err)) from err


class MediaLibraryPricesView(_View):
    """Lowest prices of a title, if a key for them is set up."""

    url = r"/api/media_library/prices/{media_type:movie|tv}/{tmdb_id:\d+}"
    name = "api:media_library:prices"

    async def get(self, request: web.Request, media_type: str, tmdb_id: str) -> web.Response:
        if not (client := _entry_data(request.app["hass"])["prices"]):
            raise web.HTTPNotFound(text="Prices are turned off")
        try:
            return self.json(await client.async_prices(media_type, int(tmdb_id)))
        except PriceError as err:
            raise web.HTTPBadGateway(text=str(err)) from err


class MediaLibraryLinksView(_View):
    """Links that open a title at the services, if a key for them is set up."""

    url = r"/api/media_library/links/{media_type:movie|tv}/{tmdb_id:\d+}"
    name = "api:media_library:links"

    async def get(self, request: web.Request, media_type: str, tmdb_id: str) -> web.Response:
        if not (client := _entry_data(request.app["hass"])["prices"]):
            raise web.HTTPNotFound(text="Title links are turned off")
        try:
            return self.json(await client.async_links(media_type, int(tmdb_id)))
        except PriceError as err:
            raise web.HTTPBadGateway(text=str(err)) from err


class MediaLibraryPersonView(_View):
    """A person with their films and series, best known first."""

    url = r"/api/media_library/person/{person_id:\d+}"
    name = "api:media_library:person"

    async def get(self, request: web.Request, person_id: str) -> web.Response:
        try:
            person = await self.tmdb(request).async_person(int(person_id))
        except TmdbError as err:
            raise web.HTTPBadGateway(text=str(err)) from err
        # A title appears once per role, so keep one of each.
        titles = {
            (credit["media_type"], credit["id"]): credit
            for credit in person.get("combined_credits", {}).get("cast", [])
            if not _GUEST_GENRES.intersection(credit.get("genre_ids") or [])
        }
        english = next(
            (t["data"].get("biography") for t in person.get("translations", {}).get("translations", [])
             if t.get("iso_639_1") == "en"),
            None,
        )
        return self.json({
            **{key: person.get(key) for key in ("id", "name", "profile_path", "birthday", "deathday", "place_of_birth")},
            "biography": person.get("biography") or english or "",
            "titles": self.summaries(
                request, sorted(titles.values(), key=lambda t: t.get("vote_count") or 0, reverse=True)
            ),
        })


class MediaLibraryHistoryView(_View):
    """What VOD Tracker recorded and what an import would change, for administrators."""

    url = "/api/media_library/history"
    name = "api:media_library:history"

    @staticmethod
    def tracker(request: web.Request) -> VodTracker:
        if not request["hass_user"].is_admin:
            raise web.HTTPForbidden()
        if not (tracker := _entry_data(request.app["hass"])["vod_tracker"]):
            raise web.HTTPNotFound(text="VOD Tracker is turned off")
        return tracker

    async def _run(self, request: web.Request, choice: dict[tuple[str, int], bool] | None = None) -> web.Response:
        tracker, tmdb = self.tracker(request), self.tmdb(request)
        store = _entry_data(request.app["hass"])["library_store"]
        try:
            report = await tracker.async_run(tmdb, store, _user_id(request), write=choice is not None, choice=choice)
        except HomeAssistantError as err:
            raise web.HTTPBadGateway(text=str(err)) from err

        async def pictured(titles: list[dict[str, Any]]) -> list[dict[str, Any]]:
            # Known to the cache since the report was made.
            basics = await asyncio.gather(*(tmdb.async_basics(t["media_type"], t["tmdb_id"]) for t in titles))
            return [{**title, **item} for title, item in zip(titles, self.summaries(request, basics), strict=True)]

        for part in ("changes", "skipped", "conflicts", "played"):
            report[part] = await pictured(report[part])
        known = iter(await pictured([title for title in report["in_progress"] if title["tmdb_id"]]))
        report["in_progress"] = [next(known) if title["tmdb_id"] else title for title in report["in_progress"]]
        return self.json(report)

    async def get(self, request: web.Request) -> web.Response:
        """Preview the import."""
        return await self._run(request)

    async def post(self, request: web.Request) -> web.Response:
        """Import the chosen titles and remember those to skip."""
        self.tracker(request)
        try:
            titles = _CHOICE(await request.json())["titles"]
        except (ValueError, vol.Invalid):
            raise web.HTTPBadRequest(text="Invalid request body") from None
        return await self._run(request, {(title["media_type"], title["tmdb_id"]): title["take"] for title in titles})


class MediaLibraryHistoryLinkView(_View):
    """Confirm which TMDB title a name in the history means."""

    url = "/api/media_library/history/link"
    name = "api:media_library:history:link"

    async def post(self, request: web.Request) -> web.Response:
        tracker = MediaLibraryHistoryView.tracker(request)
        try:
            link = _LINK(await request.json())
        except (ValueError, vol.Invalid):
            raise web.HTTPBadRequest(text="Invalid request body") from None
        if link["tmdb_id"]:
            try:
                await self.tmdb(request).async_basics(link["media_type"], link["tmdb_id"])
            except TmdbError as err:
                raise web.HTTPBadGateway(text=str(err)) from err
        await tracker.async_link(**link)
        return self.json(link)


class MediaLibraryItemsView(_View):
    """List the current user's locally stored titles."""

    url = "/api/media_library/items"
    name = "api:media_library:items"

    async def get(self, request: web.Request) -> web.Response:
        return self.json({"items": await self.saved(request)})


def async_register_views(hass: HomeAssistant) -> None:
    """Register API endpoints exactly once."""
    if hass.data.setdefault(DOMAIN, {}).get("_views_registered"):
        return
    for view in (
        MediaLibraryConfigView,
        MediaLibrarySearchView,
        MediaLibraryAvailabilityView,
        MediaLibraryDiscoverView,
        MediaLibraryHomeView,
        MediaLibraryItemView,
        MediaLibraryItemsView,
        MediaLibraryPersonView,
        MediaLibraryLinksView,
        MediaLibraryPricesView,
        MediaLibrarySeasonsView,
        MediaLibraryHistoryView,
        MediaLibraryHistoryLinkView,
    ):
        hass.http.register_view(view)
    hass.data[DOMAIN]["_views_registered"] = True
