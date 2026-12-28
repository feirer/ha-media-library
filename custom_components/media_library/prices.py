"""Lowest prices of a title and links that open it at a service, from the Streaming Availability API by Movie of the Night (optional)."""

from __future__ import annotations

import asyncio
import re
from decimal import Decimal, InvalidOperation
from time import monotonic
from typing import Any

from aiohttp import ClientError, ClientResponseError, ClientTimeout
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import TITLE_LINKS

_BASE = "https://api.movieofthenight.com/v4"
_TIMEOUT = ClientTimeout(total=15)
# A free key allows 1,000 requests a month, and prices rarely change.
# shortcut: kept in memory only, store them if restarts ever use up the quota
_CACHE_TTL = 7 * 24 * 3600


class PriceError(RuntimeError):
    """The prices could not be loaded."""


class PriceAuthError(PriceError):
    """The key is not accepted."""


class PriceCountryError(PriceError):
    """There are no prices for the country."""


class PriceClient:
    """Read prices for one country; asks once per title and week."""

    def __init__(self, hass: HomeAssistant, *, key: str, region: str) -> None:
        self._session = async_get_clientsession(hass)
        self._key = key
        self._region = region.lower()
        self._cache: dict[tuple[str, int], tuple[float, dict[str, Any]]] = {}
        self._lock = asyncio.Lock()

    async def _get(self, path: str, **params: str) -> dict[str, Any] | None:
        """Return the answer, or None for what the service does not know."""
        try:
            async with self._session.get(
                f"{_BASE}{path}", params=params, headers={"X-API-Key": self._key}, timeout=_TIMEOUT
            ) as response:
                if response.status == 404:
                    return None
                response.raise_for_status()
                return await response.json()
        except ClientResponseError as err:
            if err.status in (401, 403):
                raise PriceAuthError("The key for prices is not accepted") from None
            if err.status == 429:
                raise PriceError("The requests for prices are used up for this month") from None
            raise PriceError(f"The request for prices failed ({err.status})") from None
        except (ClientError, TimeoutError, ValueError):
            raise PriceError("The service for prices is not reachable") from None

    async def async_check(self) -> None:
        """Fail if the key or the country does not work."""
        if await self._get(f"/countries/{self._region}") is None:
            raise PriceCountryError("There are no prices for this country")

    async def async_prices(self, media_type: str, tmdb_id: int) -> dict[str, Any]:
        """Return the lowest prices of a title and, for a series, of each season that is sold as a whole."""
        return (await self._title(media_type, tmdb_id))["prices"]

    async def async_links(self, media_type: str, tmdb_id: int) -> dict[str, str]:
        """Return the links that open a title at the services it is included in, by TMDB service name."""
        return (await self._title(media_type, tmdb_id))["links"]

    async def _title(self, media_type: str, tmdb_id: int) -> dict[str, Any]:
        """Return prices and links, which come with the same answer."""
        key = media_type, tmdb_id
        async with self._lock:
            hit = self._cache.get(key)
            if hit and monotonic() - hit[0] < _CACHE_TTL:
                return hit[1]
            show = await self._get(
                f"/shows/{media_type}/{tmdb_id}", country=self._region, series_granularity="season"
            ) or {}
            prices = {"title": self._lowest(show), "seasons": {}}
            seasons = show.get("seasons") or []
            for season in seasons:
                # Seasons have no number, only a name: "Season 1", "season_1.0", or "Miniseries" for a single one.
                number = re.fullmatch(r"season[ _](\d+)(?:\.0)?", season.get("title", ""), re.IGNORECASE)
                if number or len(seasons) == 1:
                    prices["seasons"][int(number[1]) if number else 1] = self._lowest(season)
            result = {"prices": prices, "links": self._links(show)}
            self._cache[key] = (monotonic(), result)
            return result

    def _links(self, show: dict[str, Any]) -> dict[str, str]:
        links: dict[str, str] = {}
        for option in (show.get("streamingOptions") or {}).get(self._region, []):
            # What is rented, bought or part of an add-on has a page of its own that offers to pay.
            if option.get("type") not in ("subscription", "free"):
                continue
            for name, (service, form, extra) in TITLE_LINKS.items():
                if option["service"].get("id") == service and re.fullmatch(form, option.get("link") or ""):
                    links.setdefault(name, option["link"] + extra)
        return links

    def _lowest(self, item: dict[str, Any]) -> dict[str, dict[str, Any]]:
        """Return the cheapest offer to rent and to buy, in any quality."""
        lowest: dict[str, dict[str, Any]] = {}
        for option in (item.get("streamingOptions") or {}).get(self._region, []):
            kind, price = option.get("type"), option.get("price")
            # Without a price only single episodes are sold.
            if kind not in ("rent", "buy") or not price:
                continue
            try:
                amount = float(Decimal(price["amount"]))
            except InvalidOperation:
                continue
            if kind not in lowest or amount < lowest[kind]["amount"]:
                lowest[kind] = {"amount": amount, "currency": price["currency"], "service": option["service"]["name"]}
        return lowest
