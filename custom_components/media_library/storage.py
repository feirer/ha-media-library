"""Local, per-user state for WatchDB."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN

_STORAGE_VERSION = 1
# Minor bump only, so an older version of the integration can still read the file.
_STORAGE_MINOR_VERSION = 2
_STORAGE_KEY = f"{DOMAIN}.library"
_EMPTY: dict[str, Any] = {"users": {}}
_FLAGS: dict[str, Any] = {
    "watchlist": False,
    "watchlist_at": None,
    "watched": False,
    "watched_at": None,
    "ownership": [],
    "ownership_at": None,
    # {kind: [season]} if only those seasons are owned, otherwise it is the whole title; missing before 0.15.
    "ownership_seasons": {},
    "seasons": [],
    # Asked to be told about this title, also without it being on the watchlist; missing before 0.15.
    "notify": False,
    # {"text", "from", "at"}; missing in titles saved before 0.8.
    "tip": None,
    # One of RATINGS, only for watched titles; missing in titles saved before 0.13.
    "rating": None,
}
RATINGS = ("down", "neutral", "up", "double_up")


def empty_flags() -> dict[str, Any]:
    """Return the flags of a title nobody touched yet."""
    return deepcopy(_FLAGS)


def _marks(item: dict[str, Any]) -> set[int]:
    return {*item["seasons"], *([0] if item["watched"] else [])}


class _MigratingStore(Store[dict[str, Any]]):
    """Store that upgrades files written by earlier versions."""

    async def _async_migrate_func(
        self, old_major_version: int, old_minor_version: int, old_data: dict[str, Any]
    ) -> dict[str, Any]:
        """Turn the single ownership label into a list and add the new fields."""
        if old_minor_version < 2:
            for items in old_data.get("users", {}).values():
                for key, item in items.items():
                    ownership = item.get("ownership")
                    items[key] = {**empty_flags(), **item, "ownership": [ownership] if ownership else []}
        return old_data


class LibraryStore:
    """Persist personal flags locally; catalogue metadata is always fetched from TMDB."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._store = _MigratingStore(
            hass, _STORAGE_VERSION, _STORAGE_KEY, minor_version=_STORAGE_MINOR_VERSION
        )
        self._data: dict[str, Any] = deepcopy(_EMPTY)

    async def async_load(self) -> None:
        """Load persisted data once during integration setup."""
        self._data = await self._store.async_load() or deepcopy(_EMPTY)
        self._data.setdefault("users", {})

    def get_item(self, user_id: str, media_type: str, tmdb_id: int) -> dict[str, Any] | None:
        """Return a user's flags for one TMDB title."""
        key = f"{media_type}:{tmdb_id}"
        item = self._data["users"].get(user_id, {}).get(key)
        return deepcopy(item) if item else None

    def get_items(self, user_id: str) -> list[dict[str, Any]]:
        """Return every locally stored item for a user."""
        return [deepcopy(item) for item in self._data["users"].get(user_id, {}).values()]

    def get_watchlists(self) -> dict[tuple[str, int], list[str]]:
        """Return the titles to look out for, on a watchlist and unwatched or asked for, with the users who want them."""
        wanted: dict[tuple[str, int], list[str]] = {}
        for user_id, items in self._data["users"].items():
            for item in items.values():
                if item.get("notify") or (item["watchlist"] and not item["watched"]):
                    wanted.setdefault((item["media_type"], item["tmdb_id"]), []).append(user_id)
        return wanted

    def get_followed_series(self) -> dict[tuple[str, int], dict[str, list[int]]]:
        """Return the series people have seen, fully or in part, or asked for, with the seasons each of them ticked."""
        followed: dict[tuple[str, int], dict[str, list[int]]] = {}
        for user_id, items in self._data["users"].items():
            for item in items.values():
                if item["media_type"] == "tv" and (item["watched"] or item["seasons"] or item.get("notify")):
                    followed.setdefault(("tv", item["tmdb_id"]), {})[user_id] = item["seasons"]
        return followed

    def missing_seasons(self, user_id: str, tmdb_id: int, seasons: list[int]) -> list[int]:
        """Return which of the seasons a user has neither seen nor owns."""
        item = self.get_item(user_id, "tv", tmdb_id) or empty_flags()
        if item["watched"] and not item["seasons"]:
            return []
        parts = item.get("ownership_seasons", {})
        return [
            n for n in seasons
            if n not in item["seasons"] and not any(n in parts.get(kind, [n]) for kind in item["ownership"])
        ]

    @property
    def last_check(self) -> dict[str, Any]:
        """Return the settings and services seen by the last watchlist check."""
        return self._data.get("last_check", {})

    async def async_save_check(self, check: dict[str, Any]) -> None:
        """Remember the result of a watchlist check."""
        self._data["last_check"] = check
        await self._store.async_save(self._data)

    async def async_save_item(
        self, user_id: str, media_type: str, tmdb_id: int, changes: dict[str, Any], *, at: str | None = None
    ) -> dict[str, Any]:
        """Apply validated changes to one title and remember when each flag was set: now, or at the given time."""
        key = f"{media_type}:{tmdb_id}"
        user_items = self._data["users"].setdefault(user_id, {})
        item = user_items.setdefault(key, {"media_type": media_type, "tmdb_id": tmdb_id, **empty_flags()})
        if "ownership" in changes or "ownership_seasons" in changes:
            seasons = changes.get("ownership_seasons", item.get("ownership_seasons", {}))
            owned = [kind for kind in changes.get("ownership", item["ownership"]) if seasons.get(kind) != []]
            changes = {**changes, "ownership": owned, "ownership_seasons": {k: v for k, v in seasons.items() if k in owned}}
        for field in ("watchlist", "watched", "ownership"):
            if field in changes and bool(changes[field]) != bool(item[field]):
                item[f"{field}_at"] = (at or dt_util.utcnow().isoformat()) if changes[field] else None
        # Marks the user removed, 0 for the whole title or a season, so an import does not bring them back.
        before, after = _marks(item), _marks({**item, **changes})
        if (cleared := (set(item.get("cleared", [])) | before) - after) or "cleared" in item:
            item["cleared"] = sorted(cleared)
        item.update(changes)
        if not item["watched"]:
            item["rating"] = None
        await self._store.async_save(self._data)
        return deepcopy(item)
