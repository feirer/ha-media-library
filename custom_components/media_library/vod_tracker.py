"""Optional import of the playback history kept by a VOD Tracker server."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

import voluptuous as vol
from aiohttp import ClientError, ClientTimeout
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .storage import LibraryStore
from .tmdb import TmdbClient, TmdbError

SOURCE = "vod_tracker"
_API = "/api/integrations/watchdb"
_LIMIT = 500
_TIMEOUT = ClientTimeout(total=30)


def _https(url: str) -> str:
    if not url.startswith("https://"):
        raise vol.Invalid("must start with https://, because the token is sent with every request")
    return url.rstrip("/")


# Only checks of single values: an error about the whole block would print the token to the log.
VOD_TRACKER_SCHEMA = vol.Schema({
    vol.Optional("enabled", default=False): cv.boolean,
    vol.Required("base_url"): vol.All(cv.url, _https),
    vol.Required("token"): vol.All(cv.string, str.strip, vol.Length(min=1)),
    vol.Optional("lookback_days", default=30): vol.All(vol.Coerce(int), vol.Range(min=1, max=365)),
})


class VodTracker:
    """Read the history, compare it with a library and import what is certain."""

    def __init__(self, hass: HomeAssistant, config: dict[str, Any]) -> None:
        self._session = async_get_clientsession(hass)
        self._base_url = config["base_url"]
        self._headers = {"Authorization": f"Bearer {config['token']}"}
        self._lookback = timedelta(days=config["lookback_days"])
        # {"users": {user_id: [event]}}; apart from the library, so its own file stays as it is.
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.vod_tracker")
        self._lock = asyncio.Lock()

    async def _get(self, path: str, **params: Any) -> list[dict[str, Any]]:
        """Return a list from the server. No error may carry the request, because that contains the token."""
        try:
            async with self._session.get(
                f"{self._base_url}{_API}/{path}", params={"limit": _LIMIT, **params},
                headers=self._headers, timeout=_TIMEOUT, allow_redirects=False,
            ) as response:
                status = response.status
                data = await response.json(content_type=None) if status == 200 else None
        except (ClientError, TimeoutError):
            raise HomeAssistantError("VOD Tracker is not reachable") from None
        except ValueError:
            raise HomeAssistantError("VOD Tracker sent an unexpected answer") from None
        if status in (401, 403):
            raise HomeAssistantError("VOD Tracker rejected the token")
        if status != 200:
            raise HomeAssistantError(f"VOD Tracker request failed ({status})")
        if isinstance(data, dict):
            # The list may come in an envelope, such as {"sessions": [...]}.
            lists = [value for value in data.values() if isinstance(value, list)]
            data = lists[0] if len(lists) == 1 else None
        if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
            raise HomeAssistantError("VOD Tracker sent an unexpected answer")
        return data

    async def async_run(
        self, tmdb: TmdbClient, library: LibraryStore, user_id: str, *, write: bool
    ) -> dict[str, Any]:
        """Report what an import does to a library, and do it if asked to."""
        async with self._lock:
            return await self._run(tmdb, library, user_id, write)

    async def _run(self, tmdb: TmdbClient, library: LibraryStore, user_id: str, write: bool) -> dict[str, Any]:
        since = dt_util.utcnow() - self._lookback
        history, catalogue = await asyncio.gather(
            self._get("history", since=since.strftime("%Y-%m-%dT%H:%M:%SZ")), self._get("library")
        )
        found, review, in_progress, profiles = _sort(history, catalogue, since)

        keys = list(dict.fromkeys((event["media_type"], event["tmdb_id"]) for event, _ in found))
        basics = await asyncio.gather(*(tmdb.async_basics(*key) for key in keys), return_exceptions=True)
        titles: dict[tuple[str, int], dict[str, Any]] = {}
        for key, title in zip(keys, basics, strict=True):
            if isinstance(title, dict):
                titles[key] = title
            elif not isinstance(title, TmdbError):
                raise title

        stored = await self._store.async_load() or {"users": {}}
        known = {_event_key(event): event for event in stored["users"].get(user_id, [])}
        new = []
        for event, session in found:
            if (title := titles.get((event["media_type"], event["tmdb_id"]))) is None:
                review.append({**session, "reason": "tmdb_lookup_failed"})
            elif _event_key(event) not in known:
                known[_event_key(event)] = event
                new.append({**event, **_name(title), "source_title": session["show_title"] or session["title"]})
        if write and new:
            stored["users"][user_id] = list(known.values())
            await self._store.async_save(stored)

        events = defaultdict(list)
        for event in known.values():
            events[event["media_type"], event["tmdb_id"]].append(event)
        changes, conflicts = [], []
        for key, title in titles.items():
            # Read right before writing, so a mark made in the meantime counts.
            change, conflict = _decide(library.get_item(user_id, *key), title, events[key])
            about = {"media_type": key[0], "tmdb_id": key[1], **_name(title)}
            if conflict:
                conflicts.append({**about, "not_changed": conflict, "reason": "unmarked_by_hand"})
            if change:
                changes.append({**about, "set": change})
                if write:
                    await library.async_save_item(
                        user_id, *key, change, at=max(event["ended_at"] for event in events[key])
                    )
        return {
            "written": write,
            "changes": changes,
            "conflicts": conflicts,
            "review": _unique(review),
            "new_events": new,
            "in_progress": in_progress,
            # Numbers only: the ids belong to people. More than one means several people share a library.
            "profiles": {provider: len(ids) for provider, ids in profiles.items()},
            "limit_reached": len(history) >= _LIMIT or len(catalogue) >= _LIMIT,
        }


def _sort(
    history: list[dict[str, Any]], catalogue: list[dict[str, Any]], since: datetime
) -> tuple[list[tuple[dict[str, Any], dict[str, Any]]], list[dict[str, Any]], list[dict[str, Any]], dict[str, set[Any]]]:
    """Split the sessions into certain events, those to review and unfinished ones, and collect the profiles."""
    references = defaultdict(set)
    for entry in catalogue:
        references[entry.get("provider"), entry.get("providerContentId")].add(_reference(entry))
    found, review, unfinished, done = [], [], {}, set()
    profiles: dict[str, set[Any]] = defaultdict(set)
    for raw in history:
        ended = dt_util.parse_datetime(raw["endedAt"]) if isinstance(raw.get("endedAt"), str) else None
        if ended:
            ended = ended.replace(tzinfo=ended.tzinfo or UTC).astimezone(UTC)
            if ended < since:
                continue
        profiles[str(raw.get("provider"))].add(raw.get("profileId"))
        session = {
            "source": SOURCE, "provider": raw.get("provider"), "title": raw.get("title"),
            "show_title": raw.get("showTitle"), "season": raw.get("seasonNumber"),
            "episode": raw.get("episodeNumber"), "ended_at": ended and ended.isoformat(),
        }
        content = raw.get("provider"), raw.get("providerContentId")
        if raw.get("completed") is not True:
            last = unfinished.get(content)
            if last is None or (session["ended_at"] or "") > (last["ended_at"] or ""):
                unfinished[content] = {**session, "progress": raw.get("endProgress")}
            continue
        done.add(content)
        matches = references.get(content, {None})
        match = next(iter(matches)) if len(matches) == 1 else None
        if ended is None:
            review.append({**session, "reason": "no_date"})
        elif match is None:
            review.append({**session, "reason": "several_tmdb_ids" if len(matches) > 1 else "no_tmdb_id"})
        elif raw.get("mediaType") != ("movie" if match[0] == "movie" else "episode"):
            review.append({**session, "reason": "type_differs"})
        else:
            event = dict(zip(("media_type", "tmdb_id", "season", "episode"), match, strict=True))
            found.append((
                {"source": SOURCE, "provider": session["provider"], **event, "ended_at": session["ended_at"]}, session
            ))
    return found, review, [s for content, s in unfinished.items() if content not in done], profiles


def _reference(entry: dict[str, Any]) -> tuple[str, int, int | None, int | None] | None:
    """Return the TMDB title, season and episode of a library entry, or None unless all of it is given."""
    artwork = entry.get("artwork") or {}
    kind, tmdb_id = artwork.get("tmdbType"), artwork.get("tmdbId")
    season, episode = entry.get("seasonNumber"), entry.get("episodeNumber")
    if type(tmdb_id) is not int or tmdb_id < 1:
        return None
    if kind == "movie" and entry.get("mediaType") == "movie":
        return "movie", tmdb_id, None, None
    if kind == "tv" and entry.get("mediaType") == "episode" and type(season) is int and type(episode) is int:
        return "tv", tmdb_id, season, episode
    return None


def _event_key(event: dict[str, Any]) -> tuple[Any, ...]:
    """Identify an event by what happened; the ids of VOD Tracker's sessions change."""
    return tuple(event[field] for field in ("source", "provider", "media_type", "tmdb_id", "season", "episode", "ended_at"))


def _name(title: dict[str, Any]) -> dict[str, Any]:
    return {
        "title": title.get("title") or title.get("name"),
        "year": (title.get("release_date") or title.get("first_air_date") or "")[:4],
    }


def _unique(review: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Name a title once, even if it was played several times."""
    fields = ("provider", "title", "show_title", "season", "episode", "reason")
    return list({tuple(str(item[field]) for field in fields): item for item in review}.values())


def _decide(
    flags: dict[str, Any] | None, title: dict[str, Any], events: list[dict[str, Any]]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return the marks to add, and those left out because the user removed them. Never removes a mark."""
    flags = flags or {}
    if flags.get("watched"):
        return {}, {}
    cleared = flags.get("cleared", [])
    # Before 0.11 removed marks were not remembered; a title without any mark is what they left behind.
    touched = bool(flags) and not cleared and not any(
        flags.get(field) for field in ("watchlist", "ownership", "seasons", "tip")
    )
    if title["media_type"] == "movie":
        return ({}, {"watched": True}) if touched or 0 in cleared else ({"watched": True}, {})

    seen = defaultdict(set)
    for event in events:
        seen[event["season"]].add(event["episode"])
    upcoming = (title.get("next_episode_to_air") or {}).get("season_number")
    today = dt_util.now().date().isoformat()
    aired = {
        season["season_number"]: season.get("episode_count") or 0
        for season in title.get("seasons", [])
        if season["season_number"] > 0 and season.get("air_date") and season["air_date"] <= today
    }
    ticked = set(flags.get("seasons", []))
    complete = {
        number for number, count in aired.items()
        if count and number != upcoming and seen[number] >= set(range(1, count + 1))
    } - ticked
    blocked = complete if touched else complete & set(cleared)
    change: dict[str, Any] = {}
    conflict: dict[str, Any] = {"seasons": sorted(blocked)} if blocked else {}
    if complete - blocked:
        change["seasons"] = sorted(ticked | (complete - blocked))
        # The same rule as on the page: all seasons that are out make the series watched.
        if aired.keys() <= set(change["seasons"]):
            (conflict if 0 in cleared else change)["watched"] = True
    return change, conflict
