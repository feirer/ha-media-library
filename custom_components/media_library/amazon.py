"""One-time import of bought titles from "Purchases and Rentals.csv", part of the data Amazon sends on request."""

from __future__ import annotations

import asyncio
import csv
import re
import unicodedata
from io import StringIO
from typing import Any

from homeassistant.components.file_upload import process_uploaded_file
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

from .storage import LibraryStore
from .tmdb import TmdbClient, TmdbError

OWNED = "amazon_digital"
_MAX_SIZE = 10 * 1024 * 1024
_COLUMNS = ("Title", "Offer Type", "Removal Reason")
_EXAMPLES = 10
# TMDB sorts by relevance, so another title with exactly this name is not expected further back.
_PAGES = 3
_SEASON = re.compile(r"^(?P<name>.+?)[\s:,–-]*\b(?:Staffel|Season)\s+(?P<season>\d+)\b", re.IGNORECASE)
_YEAR = re.compile(r"\((\d{4})\)")
_ADDITION = re.compile(r"\[[^\]]*\]|\([^)]*\)")


def read_upload(hass: HomeAssistant, file_id: str) -> str:
    """Return the text of an uploaded file. Home Assistant deletes the file afterwards. Blocking."""
    try:
        with process_uploaded_file(hass, file_id) as path:
            if path.stat().st_size > _MAX_SIZE:
                raise ServiceValidationError("The file is too large for a list of purchases")
            return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise ServiceValidationError("The file is not a CSV file in UTF-8") from None
    except ValueError:
        raise ServiceValidationError("The upload does not exist or was used before; upload the file again") from None


def parse(text: str) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Return every bought title once, with its seasons, and how many rows were left out.

    Only name, kind of purchase and date are read; order numbers never leave this function.
    """
    reader = csv.DictReader(StringIO(text, newline=""))
    if missing := [column for column in _COLUMNS if column not in (reader.fieldnames or [])]:
        raise ServiceValidationError(f"This is not Amazon's \"Purchases and Rentals.csv\": {', '.join(missing)} missing")
    skipped = {"skipped_rentals": 0, "skipped_refunded_or_deleted": 0}
    titles: dict[tuple[str, str, str | None], dict[str, Any]] = {}
    for row in reader:
        offer, removal = ((row[column] or "").strip().upper() for column in ("Offer Type", "Removal Reason"))
        if offer == "RENTAL":
            skipped["skipped_rentals"] += 1
        elif removal in ("REFUND", "DELETED"):
            skipped["skipped_refunded_or_deleted"] += 1
        elif offer == "PURCHASE" and (raw := (row["Title"] or "").strip().strip('"').strip()):
            # "Series - Staffel 1 [dt./OV] | Episode"; a season is listed as a whole and with every episode.
            shown = raw.split(" | ")[0]
            season = _SEASON.match(shown)
            name = " ".join(_ADDITION.sub(" ", season["name"] if season else shown).split()) or shown
            year = None if season else next(iter(_YEAR.findall(shown)), None)
            title = titles.setdefault(("tv" if season else "movie", _plain(name), year), {
                "name": name, "media_type": "tv" if season else "movie", "year": year, "seasons": set(), "bought": None,
            })
            if season:
                title["seasons"].add(int(season["season"]))
            if bought := dt_util.parse_datetime(row.get("Grant Time") or ""):
                title["bought"] = max(filter(None, (title["bought"], dt_util.as_utc(bought).isoformat())))
    return list(titles.values()), skipped


def _plain(name: str) -> str:
    """Compare names without case, accents and punctuation; "&" is the same as "and"."""
    letters = unicodedata.normalize("NFKD", re.sub(r"&|\bund\b", " and ", name.casefold()))
    return " ".join(re.sub(r"[^\w\s]|_", " ", "".join(c for c in letters if not unicodedata.combining(c))).split())


async def _find(tmdb: TmdbClient, title: dict[str, Any]) -> tuple[list[dict[str, Any]], bool]:
    """Return what TMDB finds for a title and whether the first one is certain."""
    results = await tmdb.async_search_type(title["media_type"], title["name"], pages=_PAGES)
    wanted = _plain(title["name"])

    def named(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [item for item in items if wanted and wanted in {_plain(item[f] or "") for f in _NAMES if f in item}]

    same = named(results)
    if not results and len(parts := re.split(r" [-–] |: ", title["name"])) > 1:
        # TMDB finds some long names only by their last part; the whole name still has to fit.
        same = named(await tmdb.async_search_type(title["media_type"], parts[-1], pages=_PAGES))
    if title["year"]:
        same = [item for item in same if _date(item)[:4] == title["year"]]
    elif title["bought"]:
        # What came out after the purchase cannot have been bought.
        same = [item for item in same if _date(item) <= title["bought"][:10]]
    return (same, True) if len(same) == 1 else (same or results, False)


_NAMES = ("title", "original_title", "name", "original_name")


def _date(item: dict[str, Any]) -> str:
    return item.get("release_date") or item.get("first_air_date") or ""


async def async_preview(
    tmdb: TmdbClient, store: LibraryStore, user_id: str, text: str
) -> tuple[dict[str, Any], dict[tuple[str, int], str | None]]:
    """Return the report for the user, and the certain titles with the date of purchase for the import."""
    titles, skipped = parse(text)
    found = await asyncio.gather(*(_find(tmdb, title) for title in titles), return_exceptions=True)
    importable: dict[tuple[str, int], dict[str, Any]] = {}
    owned: dict[tuple[str, int], dict[str, Any]] = {}
    bought: dict[tuple[str, int], str | None] = {}
    ambiguous, unmatched = [], []
    for title, result in zip(titles, found, strict=True):
        if isinstance(result, TmdbError):
            # Without an answer for one title the counts would be wrong.
            raise result
        if isinstance(result, BaseException):
            raise result
        items, certain = result
        entry = {"source_title": title["name"], "media_type": title["media_type"]}
        if title["seasons"]:
            entry["seasons"] = sorted(title["seasons"])
        if not items:
            unmatched.append(entry)
        elif not certain:
            ambiguous.append({**entry, "candidates": [_candidate(item) for item in items[:5]]})
        else:
            key = title["media_type"], items[0]["id"]
            flags = store.get_item(user_id, *key) or {}
            # Several editions can be the same title at TMDB.
            (owned if OWNED in flags.get("ownership", []) else importable).setdefault(key, {**entry, **_candidate(items[0])})
            bought.setdefault(key, title["bought"])
    report = {
        "importable": len(importable), "already_owned": len(owned), **skipped,
        "ambiguous": len(ambiguous), "unmatched": len(unmatched),
        "examples": list(importable.values())[:_EXAMPLES],
        "titles": {
            "importable": list(importable.values()), "already_owned": list(owned.values()),
            "ambiguous": ambiguous, "unmatched": unmatched,
        },
    }
    return report, {key: bought[key] for key in importable}


def _candidate(item: dict[str, Any]) -> dict[str, Any]:
    return {"tmdb_id": item["id"], "title": item.get("title") or item.get("name"), "year": _date(item)[:4]}


async def async_import(store: LibraryStore, user_id: str, titles: dict[tuple[str, int], str | None]) -> int:
    """Add the ownership to previewed titles and return how many did not have it yet."""
    added = 0
    for key, bought in titles.items():
        ownership = (store.get_item(user_id, *key) or {}).get("ownership", [])
        if OWNED not in ownership:
            await store.async_save_item(user_id, *key, {"ownership": sorted([*ownership, OWNED])}, at=bought)
            added += 1
    return added
