"""Small async TMDB client; presentation stays in the frontend."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Awaitable, Callable
from time import monotonic
from typing import Any

from aiohttp import ClientError, ClientResponseError, ClientTimeout
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .const import DEFAULT_LANGUAGE, TMDB_API_BASE

_CACHE_TTL = 24 * 60 * 60
_CACHE_SIZE = 1000
_TIMEOUT = ClientTimeout(total=15)
# Offers inside another service, plans with ads and shops that only rent or sell.
_NOT_A_SERVICE = re.compile(r"\b(ama?zon|apple tv|roku) .*channel\s*$| with ads$| store$|^amazon video$|^google play movies$", re.IGNORECASE)
_STREAMING = ("flatrate", "free", "ads")


class TmdbClient:
    """Read catalogue data and JustWatch-sourced provider availability from TMDB."""

    def __init__(self, hass: HomeAssistant, *, api_key: str, region: str, services: list[str], language: str = DEFAULT_LANGUAGE) -> None:
        self._session = async_get_clientsession(hass)
        self._api_key = api_key
        self.region = region.upper()
        self.services = services
        self.language = language
        self._cache: dict[tuple[Any, ...], tuple[float, Any]] = {}
        # TMDB allows roughly 40 requests per second; a large library would exceed that at once.
        self._limit = asyncio.Semaphore(4)

    async def _get(self, path: str, **params: Any) -> dict[str, Any]:
        query = {"api_key": self._api_key, "language": "de-DE" if self.language == "de" else self.language, **params}
        try:
            async with self._session.get(f"{TMDB_API_BASE}{path}", params=query, timeout=_TIMEOUT) as response:
                response.raise_for_status()
                return await response.json()
        except ClientResponseError as err:
            if err.status == 401:
                raise TmdbAuthError("TMDB rejected the API key") from err
            if err.status == 404:
                raise TmdbNotFoundError("TMDB does not know this title (404)") from err
            raise TmdbError(f"TMDB request failed ({err.status})") from err
        except (ClientError, TimeoutError) as err:
            raise TmdbError("TMDB is not reachable") from err

    async def _cached(self, key: tuple[Any, ...], fetch: Callable[[], Awaitable[Any]]) -> Any:
        """Return a value fetched within the last day; failures are not kept."""
        async with self._limit:
            hit = self._cache.get(key)
            if hit and monotonic() - hit[0] < _CACHE_TTL:
                return hit[1]
            value = await fetch()
            if len(self._cache) >= _CACHE_SIZE:
                # shortcut: drops everything at the limit, evict single entries if that is ever noticeable
                self._cache.clear()
            self._cache[key] = (monotonic(), value)
            return value

    async def _get_cached(self, path: str, **params: Any) -> dict[str, Any]:
        return await self._cached((path, *sorted(params.items())), lambda: self._get(path, **params))

    def service_names(self, providers: dict[str, Any]) -> list[str]:
        """Return the user's services that stream a title, given its regional provider data."""
        names = [provider["provider_name"] for kind in _STREAMING for provider in providers.get(kind, [])]
        return [service for service in self.services if any(_belongs_to(name, service) for name in names)]

    def offers(self, providers: dict[str, Any]) -> dict[str, list[str]]:
        """Return the user's services with a title and where else it streams or can be rented or bought. TMDB has no prices."""
        def names(*kinds: str) -> list[str]:
            return list(dict.fromkeys(provider["provider_name"] for kind in kinds for provider in providers.get(kind, [])))

        stream = [name for name in names(*_STREAMING) if not any(_belongs_to(name, own) for own in self.services)]
        return {
            "services": self.service_names(providers),
            # The same service booked through Amazon or Apple only makes the list longer.
            "stream": [name for name in stream if not name.lower().endswith(" channel")] or stream,
            "rent": names("rent"),
            "buy": names("buy"),
        }

    async def async_season_offers(self, tmdb_id: int, *, fresh: bool = False) -> dict[int, dict[str, list[str]]]:
        """Return the offers of every released season, cached for a day unless fresh."""
        seasons = sorted(aired_seasons(await self.async_basics("tv", tmdb_id)))
        # TMDB answers at most 20 of them at once.

        async def page(part: list[int]) -> dict[str, Any]:
            path, fields = f"/tv/{tmdb_id}", ",".join(f"season/{n}/watch/providers" for n in part)
            if fresh:
                self._cache.pop((path, ("append_to_response", fields)), None)
            return await self._get_cached(path, append_to_response=fields)

        pages = await asyncio.gather(*(page(seasons[i:i + 20]) for i in range(0, len(seasons), 20)))
        found = {field: value for page in pages for field, value in page.items()}
        return {
            n: self.offers(found[field].get("results", {}).get(self.region, {}))
            for n in seasons if (field := f"season/{n}/watch/providers") in found
        }

    async def async_check_key(self) -> None:
        """Raise TmdbAuthError if TMDB does not accept the API key."""
        await self._get("/configuration")

    async def async_providers(self) -> list[str]:
        """Return the streaming services of the region, best known first."""
        pages = await asyncio.gather(
            *(self._get_cached(f"/watch/providers/{t}", watch_region=self.region) for t in ("movie", "tv"))
        )
        ranks = {
            provider["provider_name"]: provider.get("display_priorities", {}).get(self.region, 999)
            for page in pages for provider in page.get("results", [])
        }
        return sorted((name for name in ranks if not _NOT_A_SERVICE.search(name)), key=lambda n: (ranks[n], n))

    async def async_search(self, query: str, *, page: int = 1) -> list[dict[str, Any]]:
        """Search movies and TV series together; excludes people/results without media."""
        data = await self._get("/search/multi", query=query, page=page, include_adult="false")
        return [item for item in data.get("results", []) if item.get("media_type") in {"movie", "tv"}]

    async def async_details(self, media_type: str, tmdb_id: int) -> dict[str, Any]:
        """Return detail, cast, trailers, related titles and regional provider data in one request."""
        return await self._get(
            f"/{media_type}/{tmdb_id}",
            append_to_response="credits,recommendations,similar,videos,watch/providers",
            include_video_language=f"{self.language},en",
        )

    async def async_basics(self, media_type: str, tmdb_id: int, *, fresh: bool = False) -> dict[str, Any]:
        """Return what lists need, including the user's services, cached for a day unless fresh."""
        key = ("basics", media_type, tmdb_id)
        if fresh:
            self._cache.pop(key, None)

        async def fetch() -> dict[str, Any]:
            data = await self._get(f"/{media_type}/{tmdb_id}", append_to_response="watch/providers")
            providers = data.pop("watch/providers", {}).get("results", {}).get(self.region, {})
            return {**data, "media_type": media_type, "services": self.service_names(providers), "watch_link": providers.get("link")}

        return await self._cached(key, fetch)

    async def async_recommendations(self, media_type: str, tmdb_id: int) -> list[dict[str, Any]]:
        """Return titles TMDB recommends for a title."""
        data = await self._get_cached(f"/{media_type}/{tmdb_id}/recommendations")
        return [{"media_type": media_type, **item} for item in data.get("results", [])]

    async def async_person(self, person_id: int) -> dict[str, Any]:
        """Return a person with all their roles."""
        return await self._get_cached(f"/person/{person_id}", append_to_response="combined_credits,translations")

    async def async_collection(self, collection_id: int) -> dict[str, Any]:
        """Return all films in a TMDB collection, e.g. a trilogy."""
        return await self._get_cached(f"/collection/{collection_id}")

    async def async_genres(self, media_type: str) -> dict[str, int]:
        """Return genre ids by name; films and series use different genres."""
        data = await self._get_cached(f"/genre/{media_type}/list")
        return {genre["name"]: genre["id"] for genre in data.get("genres", [])}

    async def _provider_ids(self, media_type: str, service: str) -> str:
        """Look up a service's ids, because TMDB uses different ones per region."""
        data = await self._get_cached(f"/watch/providers/{media_type}", watch_region=self.region)
        return "|".join(
            str(provider["provider_id"])
            for provider in data.get("results", [])
            if _belongs_to(provider["provider_name"], service)
        )

    async def async_discover(
        self,
        media_types: list[str],
        services: list[str],
        *,
        genre: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        min_rating: float | None = None,
        sort: str = "popular",
        page: int = 1,
    ) -> dict[str, Any]:
        """Return titles of the given services, each tagged with the services that carry it."""

        async def one(media_type: str, service: str) -> tuple[str, str, dict[str, Any]]:
            date_field = "primary_release_date" if media_type == "movie" else "first_air_date"
            params: dict[str, Any] = {
                "page": page,
                "include_adult": "false",
                "watch_region": self.region,
                "with_watch_monetization_types": "|".join(_STREAMING),
                "sort_by": {
                    "popular": "popularity.desc",
                    "rating": "vote_average.desc",
                    "newest": f"{date_field}.desc",
                }[sort],
            }
            if genre:
                genre_id = (await self.async_genres(media_type)).get(genre)
                if genre_id is None:
                    return media_type, service, {}
                params["with_genres"] = genre_id
            if not (provider_ids := await self._provider_ids(media_type, service)):
                return media_type, service, {}
            params["with_watch_providers"] = provider_ids
            if date_from:
                params[f"{date_field}.gte"] = date_from
            if date_to:
                params[f"{date_field}.lte"] = date_to
            if min_rating:
                params["vote_average.gte"] = min_rating
            if min_rating or sort != "popular":
                # Otherwise a single 10/10 vote leads the list.
                params["vote_count.gte"] = 200 if sort == "rating" else 20
            return media_type, service, await self._get_cached(f"/discover/{media_type}", **params)

        # One request per service, because TMDB does not say which service a result came from.
        pages = await asyncio.gather(*(one(m, s) for m in media_types for s in services))
        titles: dict[tuple[str, int], dict[str, Any]] = {}
        for media_type, service, data in pages:
            for item in data.get("results", []):
                title = titles.setdefault((media_type, item["id"]), {**item, "media_type": media_type, "services": []})
                title["services"].append(service)
        sort_key = {
            "popular": lambda t: t.get("popularity") or 0,
            "rating": lambda t: t.get("vote_average") or 0,
            "newest": lambda t: t.get("release_date") or t.get("first_air_date") or "",
        }[sort]
        return {
            "results": sorted(titles.values(), key=sort_key, reverse=True),
            "more": any(data.get("total_pages", 0) > page for _, _, data in pages),
        }


def aired_seasons(title: dict[str, Any]) -> dict[int, int]:
    """Return the seasons that are out with their number of episodes; specials do not count."""
    today = dt_util.now().date().isoformat()
    return {
        season["season_number"]: season.get("episode_count") or 0
        for season in title.get("seasons", [])
        if season["season_number"] > 0 and season.get("air_date") and season["air_date"] <= today
    }


def _belongs_to(name: str, service: str) -> bool:
    """Match a service and its plans with ads, such as "Netflix Standard with Ads", but not "WOW Presents Plus" for "WOW"."""
    return name == service or (name.startswith(f"{service} ") and name.endswith(" with Ads"))


class TmdbError(RuntimeError):
    """A TMDB request could not be completed."""


class TmdbNotFoundError(TmdbError):
    """TMDB has no title with this number."""


class TmdbAuthError(TmdbError):
    """TMDB does not accept the API key."""
