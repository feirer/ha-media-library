"""Reminders for titles, kept per user and announced at the chosen time."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any
from uuid import uuid4

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN, EVENT_REMINDER, PANEL_URL
from .watcher import async_push, async_texts, is_active


class Reminders:
    """Store reminders and fire each of them once, also if Home Assistant was off at the time."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        # {"users": {user_id: [reminder]}}; apart from the library, so older versions can still read that file.
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.reminders")
        self._users: dict[str, list[dict[str, Any]]] = {}
        self._timers: dict[str, Callable[[], None]] = {}

    async def async_load(self) -> None:
        self._users = (await self._store.async_load() or {}).get("users", {})

    async def _save(self) -> None:
        await self._store.async_save({"users": self._users})

    def start(self) -> None:
        """Schedule everything that has not been announced; what is overdue follows at once."""
        for user_id, reminders in self._users.items():
            for reminder in reminders:
                self._schedule(user_id, reminder)

    def stop(self) -> None:
        for reminder_id in list(self._timers):
            self._cancel(reminder_id)

    def _cancel(self, reminder_id: str) -> None:
        if cancel := self._timers.pop(reminder_id, None):
            cancel()

    def _schedule(self, user_id: str, reminder: dict[str, Any]) -> None:
        self._cancel(reminder["id"])
        if reminder["fired_at"] or reminder["completed_at"]:
            return

        async def fire(_now: datetime) -> None:
            self._timers.pop(reminder["id"], None)
            await self._fire(user_id, reminder)

        self._timers[reminder["id"]] = async_track_point_in_utc_time(
            self._hass, fire, dt_util.parse_datetime(reminder["remind_at"], raise_on_error=True)
        )

    async def _fire(self, user_id: str, reminder: dict[str, Any]) -> None:
        # Saved first, so a problem while sending does not repeat the reminder after every restart.
        reminder["fired_at"] = dt_util.utcnow().isoformat()
        await self._save()
        if not await is_active(self._hass, user_id):
            return
        self._hass.bus.async_fire(EVENT_REMINDER, {
            "user_id": user_id, **{field: reminder[field] for field in ("media_type", "tmdb_id", "title", "note")},
        })
        texts = await async_texts(self._hass, user_id)
        title = texts["reminder_title"].format(title=reminder["title"])
        message = reminder["note"] or texts["reminder_message"]
        url = f"/{PANEL_URL}/{reminder['media_type']}/{reminder['tmdb_id']}"
        persistent_notification.async_create(
            self._hass, f"{message}\n\n[WatchDB]({url})", title, _notification_id(reminder["id"])
        )
        await async_push(self._hass, user_id, title, message, url, _notification_id(reminder["id"]))

    async def async_add(
        self, user_id: str, media_type: str, tmdb_id: int, title: str, remind_at: datetime, note: str
    ) -> dict[str, Any]:
        """Add a reminder; the same title at the same time stays one reminder."""
        key = {"media_type": media_type, "tmdb_id": tmdb_id, "remind_at": dt_util.as_utc(remind_at).isoformat()}
        reminders = self._users.setdefault(user_id, [])
        reminder = next((r for r in reminders if not r["completed_at"] and {**r, **key} == r), None)
        if reminder is None:
            reminder = {"id": uuid4().hex, **key, "fired_at": None, "completed_at": None}
            reminders.append(reminder)
        reminder.update(title=title, note=note)
        self._schedule(user_id, reminder)
        await self._save()
        return _public(reminder)

    def get(self, user_id: str, *, completed: bool = False) -> list[dict[str, Any]]:
        """Return a user's reminders, the next one first."""
        found = [r for r in self._users.get(user_id, []) if completed or not r["completed_at"]]
        return [_public(r) for r in sorted(found, key=lambda r: r["remind_at"])]

    async def async_finish(self, user_id: str, reminder_id: str, *, remove: bool) -> dict[str, Any] | None:
        """Complete or remove a reminder and take its notification away; None if the user has no such reminder."""
        reminders = self._users.get(user_id, [])
        if not (reminder := next((r for r in reminders if r["id"] == reminder_id), None)):
            return None
        self._cancel(reminder_id)
        if remove:
            reminders.remove(reminder)
        else:
            reminder["completed_at"] = reminder["completed_at"] or dt_util.utcnow().isoformat()
        persistent_notification.async_dismiss(self._hass, _notification_id(reminder_id))
        await self._save()
        return _public(reminder)


def _notification_id(reminder_id: str) -> str:
    return f"{DOMAIN}_reminder_{reminder_id}"


def _public(reminder: dict[str, Any]) -> dict[str, Any]:
    remind_at = dt_util.parse_datetime(reminder["remind_at"], raise_on_error=True)
    return {
        **{field: reminder[field] for field in ("id", "media_type", "tmdb_id", "title", "note")},
        "remind_at": dt_util.as_local(remind_at).isoformat(),
        "status": "completed" if reminder["completed_at"] else "due" if reminder["fired_at"] else "planned",
    }
