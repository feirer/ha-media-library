"""Small async TMDB client; presentation stays in the future card layer."""

from __future__ import annotations

import asyncio
from time import monotonic
from typing import Any

from aiohttp import ClientResponseError
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import TMDB_API_BASE

_BASICS_TTL = 24 * 60 * 60


class TmdbClient:
    """Read catalogue data and JustWatch-sourced provider availability from TMDB."""

    def __init__(self, hass: HomeAssistant, *, api_key: str, region: str) -> None:
        self._session = async_get_clientsession(hass)
        self._api_key = api_key
        self.region = region.upper()
        self._basics: dict[tuple[str, int], tuple[float, dict[str, Any]]] = {}
        # TMDB allows roughly 40 requests per second; a large library would exceed that at once.
        self._basics_limit = asyncio.Semaphore(4)

    async def _get(self, path: str, **params: Any) -> dict[str, Any]:
        query = {"api_key": self._api_key, "language": "de-AT", **params}
        async with self._session.get(f"{TMDB_API_BASE}{path}", params=query) as response:
            try:
                response.raise_for_status()
            except ClientResponseError as err:
                raise TmdbError(f"TMDB request failed ({err.status})") from err
            return await response.json()

    async def async_search(self, query: str, *, page: int = 1) -> list[dict[str, Any]]:
        """Search movies and TV series together; excludes people/results without media."""
        data = await self._get("/search/multi", query=query, page=page, include_adult="false")
        return [item for item in data.get("results", []) if item.get("media_type") in {"movie", "tv"}]

    async def async_details(self, media_type: str, tmdb_id: int) -> dict[str, Any]:
        """Return detail, cast, related titles and regional provider data in one request."""
        if media_type not in {"movie", "tv"}:
            raise ValueError(f"Unsupported media type: {media_type}")
        return await self._get(
            f"/{media_type}/{tmdb_id}",
            append_to_response="credits,recommendations,similar,watch/providers",
        )

    async def async_basics(self, media_type: str, tmdb_id: int) -> dict[str, Any]:
        """Return title, poster and date for lists, cached for a day."""
        key = (media_type, tmdb_id)
        async with self._basics_limit:
            cached = self._basics.get(key)
            if cached and monotonic() - cached[0] < _BASICS_TTL:
                return cached[1]
            data = await self._get(f"/{media_type}/{tmdb_id}")
            self._basics[key] = (monotonic(), data)
            return data

    async def async_collection(self, collection_id: int) -> dict[str, Any]:
        """Return all films in a TMDB collection, e.g. a trilogy."""
        return await self._get(f"/collection/{collection_id}")

    async def async_person(self, person_id: int) -> dict[str, Any]:
        """Return biography and combined film/series credits for a person."""
        return await self._get(f"/person/{person_id}", append_to_response="combined_credits")


class TmdbError(RuntimeError):
    """A TMDB request could not be completed."""
