"""Local, per-user state for Media Library."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN

_STORAGE_VERSION = 1
_STORAGE_KEY = f"{DOMAIN}.library"
_EMPTY: dict[str, Any] = {"users": {}}


class LibraryStore:
    """Persist personal flags locally; catalogue metadata is always fetched from TMDB."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._store = Store[dict[str, Any]](hass, _STORAGE_VERSION, _STORAGE_KEY)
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

    async def async_save_item(
        self,
        user_id: str,
        media_type: str,
        tmdb_id: int,
        *,
        watchlist: bool | None = None,
        watched: bool | None = None,
        ownership: str | None = None,
        set_ownership: bool = False,
    ) -> dict[str, Any]:
        """Upsert local flags. Ownership is a free label, e.g. blu_ray or amazon_digital."""
        key = f"{media_type}:{tmdb_id}"
        user_items = self._data["users"].setdefault(user_id, {})
        item = user_items.setdefault(
            key,
            {"media_type": media_type, "tmdb_id": tmdb_id, "watchlist": False, "watched": False, "ownership": None},
        )
        if watchlist is not None:
            item["watchlist"] = watchlist
        if watched is not None:
            item["watched"] = watched
        if set_ownership:
            item["ownership"] = ownership
        await self._store.async_save(self._data)
        return deepcopy(item)
