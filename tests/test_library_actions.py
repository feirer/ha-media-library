"""Tests for ownership, seasons, recommendations, reminders and the Amazon import."""

import json
from datetime import timedelta
from pathlib import Path

import pytest
import voluptuous as vol
import yaml
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_capture_events, async_fire_time_changed

from custom_components.media_library.const import DOMAIN

from test_actions import _run
from test_api import API, _custom_integrations, _setup  # noqa: F401

MOVIE, TV = {"media_type": "movie", "tmdb_id": 1}, {"media_type": "tv", "tmdb_id": 2}
AMAZON = "Amazon Prime Video – digital gekauft"
SEASONS = [{"season_number": n, "episode_count": 1, "air_date": d} for n, d in ((0, "2010-01-01"), (1, "2011-01-01"), (2, "2012-01-01"), (3, "2999-01-01"))]


@pytest.fixture
async def run(hass, hass_admin_user, aioclient_mock):
    """Set up WatchDB with one movie and one series and return a function that runs its actions."""
    aioclient_mock.get(f"{API}/movie/1", json={"id": 1, "title": "Dune", "release_date": "2021-09-15"})
    aioclient_mock.get(f"{API}/movie/6", json={"id": 6, "title": "Saga: Salt and Sand"})
    aioclient_mock.get(f"{API}/movie/404", status=404)
    aioclient_mock.get(f"{API}/tv/2", json={"id": 2, "name": "Show", "seasons": SEASONS})
    entry = await _setup(hass)

    async def action(name, **data):
        return await _run(hass, name, data, hass_admin_user)

    action.entry, action.user = entry, hass_admin_user.id
    return action


def test_every_action_is_described():
    folder = Path(__file__).parents[1] / "custom_components/media_library"
    fields = {name: set(action["fields"]) for name, action in yaml.safe_load((folder / "services.yaml").read_text()).items()}
    for file in ("strings.json", "translations/en.json", "translations/de.json"):
        texts = json.loads((folder / file).read_text())["services"]
        assert {name: set(action["fields"]) for name, action in texts.items()} == fields


async def test_ownership_is_added_and_removed_one_by_one(run):
    await run("update_title", **MOVIE, ownership_add=["blu_ray"], watchlist=True)
    title = await run("update_title", **MOVIE, ownership_add=AMAZON)
    assert (title["ownership"], title["changed"], title["watchlist"]) == ([AMAZON, "Blu-ray"], ["ownership"], True)
    assert (await run("update_title", **MOVIE, ownership_add=["amazon_digital"]))["changed"] == []
    assert [t["title"] for t in (await run("get_titles", list="owned"))["titles"]] == ["Dune"]
    assert (await run("update_title", **MOVIE, ownership_remove=[AMAZON, "other"]))["ownership"] == ["Blu-ray"]
    with pytest.raises(vol.Invalid, match="unknown ownership"):
        await run("update_title", **MOVIE, ownership_add=["VHS"])
    with pytest.raises(ServiceValidationError, match="add and remove"):
        await run("update_title", **MOVIE, ownership_add=["other"], ownership_remove=["other"])


async def test_seasons_follow_the_rules_of_the_page(run):
    one = await run("update_title", **TV, seasons_add=[1])
    assert (one["seasons_watched"], one["watched"]) == ([1], False)
    assert (await run("update_title", **TV, watched=False))["seasons_watched"] == [1]
    both = await run("update_title", **TV, seasons_add=2)
    assert (both["seasons_watched"], both["watched"], both["changed"]) == ([1, 2], True, ["seasons", "watched"])
    assert (await run("update_title", **TV, seasons_add=[1, 2]))["changed"] == []
    less = await run("update_title", **TV, seasons_remove=[1])
    assert (less["seasons_watched"], less["watched"]) == ([2], False)
    assert (await run("update_title", **TV, watched=True))["seasons_watched"] == [1, 2]
    for wrong, message in (({**TV, "seasons_add": [3]}, "released"), ({**MOVIE, "seasons_add": [1]}, "Only series"), ({**TV, "seasons_add": [1], "watched": True}, "either")):
        with pytest.raises(ServiceValidationError, match=message):
            await run("update_title", **wrong)


async def test_recommendations_stay_off_the_watchlist(run):
    first = await run("add_recommendation", **MOVIE, reason="You liked Arrival.", **{"from": "Jasper"})
    assert (first["tip"]["text"], first["tip"]["from"], first["watchlist"]) == ("You liked Arrival.", "Jasper", False)
    again = await run("add_recommendation", **MOVIE, reason="You liked Arrival. ", **{"from": "Jasper"})
    assert (again["tip"], again["changed"]) == (first["tip"], [])
    assert (await run("remove_recommendation", **MOVIE))["tip"] is None
    assert (await run("remove_recommendation", **MOVIE))["changed"] == []
    with pytest.raises(ServiceValidationError, match="no movie with the number 404"):
        await run("add_recommendation", media_type="movie", tmdb_id=404, reason="x")


async def test_reminders_are_announced_once(hass, run):
    events = async_capture_events(hass, "media_library_reminder")
    soon = dt_util.utcnow() + timedelta(hours=1)
    added = await run("add_reminder", **MOVIE, remind_at=soon.isoformat(), note="Together")
    assert (added["title"], added["status"]) == ("Dune", "planned")
    assert (await run("add_reminder", **MOVIE, remind_at=soon.isoformat(), note="Alone"))["id"] == added["id"]
    dropped = await run("add_reminder", **TV, remind_at=soon.isoformat())
    await run("remove_reminder", reminder_id=dropped["id"])
    # The settings were changed: still only one timer.
    await hass.config_entries.async_reload(run.entry.entry_id)
    for hours in (2, 3):
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(hours=hours))
        await hass.async_block_till_done(wait_background_tasks=True)
    assert [event.data for event in events] == [{"user_id": run.user, **MOVIE, "title": "Dune", "note": "Alone"}]
    notes = hass.data["persistent_notification"]
    assert [(n["title"], "Alone" in n["message"]) for n in notes.values()] == [("Reminder: Dune", True)]
    assert [r["status"] for r in (await run("list_reminders"))["reminders"]] == ["due"]

    await run("complete_reminder", reminder_id=added["id"])
    assert (await run("list_reminders"), len(notes)) == ({"reminders": []}, 0)
    assert [r["status"] for r in (await run("list_reminders", include_completed=True))["reminders"]] == ["completed"]
    with pytest.raises(ServiceValidationError, match="no such reminder"):
        await run("complete_reminder", reminder_id=dropped["id"])
    with pytest.raises(ServiceValidationError, match="future"):
        await run("add_reminder", **MOVIE, remind_at="2020-01-01T10:00:00+01:00")


async def test_a_reminder_missed_while_off_follows_after_the_start(hass, hass_storage, hass_admin_user):
    events = async_capture_events(hass, "media_library_reminder")
    old = {**MOVIE, "title": "Dune", "note": "", "completed_at": None}
    hass_storage[f"{DOMAIN}.reminders"] = {"version": 1, "minor_version": 1, "key": f"{DOMAIN}.reminders", "data": {"users": {hass_admin_user.id: [
        {**old, "id": "missed", "remind_at": "2020-01-01T10:00:00+00:00", "fired_at": None},
        {**old, "id": "told", "remind_at": "2020-01-01T10:00:00+00:00", "fired_at": "2020-01-01T10:00:00+00:00"},
    ]}}}
    await _setup(hass)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(events) == 1
    saved = hass_storage[f"{DOMAIN}.reminders"]["data"]["users"][hass_admin_user.id]
    assert all(reminder["fired_at"] for reminder in saved)


CSV = '''\ufeffGrant Time,Offer Type,Order ID,Removal Reason,Title
2022-01-01T10:00:00.000Z,PURCHASE,SECRET-1,Not Available,"""Dune [dt./OV]"""
2022-01-02T10:00:00.000Z,PURCHASE,SECRET-2,Not Available,"""Dune (Extended Edition)"""
2022-01-01T10:00:00.000Z,PURCHASE,SECRET-3,Not Available,"""Show - Staffel 1"""
2022-01-01T10:00:00.000Z,PURCHASE,SECRET-3,Not Available,"""Show - Staffel 1 [dt./OV] | Pilot, the ""first"" one"""
2022-01-01T10:00:00.000Z,PURCHASE,SECRET-4,Not Available,"""Show Staffel 2 | Other"""
2022-01-01T10:00:00.000Z,PURCHASE,SECRET-5,Not Available,"""Twins"""
2022-01-01T10:00:00.000Z,PURCHASE,SECRET-6,Not Available,"""Almost"""
2022-01-01T10:00:00.000Z,PURCHASE,SECRET-7,Not Available,"""Nothing"""
2022-01-01T10:00:00.000Z,PURCHASE,SECRET-7,Not Available,"""Saga - Salt & Sand"""
2022-01-01T10:00:00.000Z,PURCHASE,SECRET-8,REFUND,"""Refunded"""
2022-01-01T10:00:00.000Z,PURCHASE,SECRET-9,DELETED,"""Deleted"""
2022-01-01T10:00:00.000Z,RENTAL,SECRET-10,EXPIRED,"""Rented"""
2022-01-01T10:00:00.000Z,RENTAL,SECRET-11,Not Available,"""Rented"""
'''


async def test_amazon_purchases(hass, hass_client, hass_storage, aioclient_mock, run):
    results = {
        # The second Dune came out after the purchase.
        "Dune": [{"id": 1, "title": "Dune", "release_date": "2021-09-15"}, {"id": 9, "title": "DUNE!", "release_date": "2030-01-01"}],
        "Twins": [{"id": 3, "title": "Twins", "release_date": "1988-01-01"}, {"id": 4, "title": "Zwillinge", "original_title": "Twins", "release_date": "1999-01-01"}],
        "Almost": [{"id": 5, "title": "Almost Famous", "release_date": "2000-01-01"}], "Nothing": [],
        "Saga - Salt & Sand": [], "Salt & Sand": [{"id": 6, "title": "Saga: Salt and Sand"}, {"id": 7, "title": "Salt & Sand"}],
    }
    for name, found in results.items():
        aioclient_mock.get(f"{API}/search/movie", params={
            "api_key": "test", "language": "de-DE", "page": "1", "query": name, "include_adult": "false",
        }, json={"results": found})
    aioclient_mock.get(f"{API}/search/tv", json={"results": [{"id": 2, "name": "Show", "first_air_date": "2011-01-01"}]})
    client = await hass_client()

    async def upload(text):
        return (await (await client.post("/api/file_upload", data={"file": text.encode()})).json())["file_id"]

    with pytest.raises(ServiceValidationError, match="preview first"):
        await run("amazon_purchases_import", confirm=True)
    file = await upload(CSV)
    report = await run("amazon_purchases_preview", file=file)
    assert {field: report[field] for field in list(report)[:6]} == {
        "importable": 3, "already_owned": 0, "skipped_rentals": 2, "skipped_refunded_or_deleted": 2, "ambiguous": 2, "unmatched": 1,
    }
    assert [(t["title"], t.get("seasons")) for t in report["examples"]] == [("Dune", None), ("Show", [1, 2]), ("Saga: Salt and Sand", None)]
    assert [[c["tmdb_id"] for c in t["candidates"]] for t in report["titles"]["ambiguous"]] == [[3, 4], [5]]
    with pytest.raises(ServiceValidationError, match="upload the file again"):
        await run("amazon_purchases_preview", file=file)
    with pytest.raises(ServiceValidationError, match="confirm"):
        await run("amazon_purchases_import", confirm=False)
    assert (await run("get_titles", list="owned"))["titles"] == []

    await run("update_title", **MOVIE, ownership_add=["blu_ray"], watched=True)
    assert await run("amazon_purchases_import", confirm=True) == {"imported": 3, "already_owned": 0}
    owned = {t["title"]: t for t in (await run("get_titles", list="owned"))["titles"]}
    assert (owned["Dune"]["ownership"], owned["Dune"]["watched"], owned["Show"]["ownership"]) == ([AMAZON, "Blu-ray"], True, [AMAZON])
    again = await run("amazon_purchases_preview", file=await upload(CSV))
    assert (again["importable"], again["already_owned"]) == (0, 3)
    assert "SECRET" not in json.dumps([report, again, hass_storage.get(f"{DOMAIN}.library")])
    with pytest.raises(ServiceValidationError, match="Title, Offer Type"):
        await run("amazon_purchases_preview", file=await upload("a,b\n1,2\n"))
