"""Tests for the daily watchlist check."""

from datetime import timedelta

import pytest
from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntryState
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.media_library import watcher
from custom_components.media_library.const import DOMAIN, EVENT_AVAILABLE

from test_api import API, _custom_integrations, _on, _setup  # noqa: F401


@pytest.fixture
def messages(hass):
    return persistent_notification._async_get_or_create_notifications(hass)


async def _check(hass, entry, aioclient_mock, *services, status=200):
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/movie/1", status=status, json={"id": 1, "title": "Film", "watch/providers": _on(*services)})
    data = hass.data[DOMAIN][entry.entry_id]
    await watcher.async_check_titles(hass, data["tmdb"], data["library_store"], data["settings"])
    await hass.async_block_till_done()


async def _save(hass_client, **flags):
    await (await hass_client()).post("/api/media_library/item/movie/1", json=flags)


async def test_announces_once_when_a_title_arrives(hass, hass_client, aioclient_mock, messages):
    hass.config.language = "de"
    entry = await _setup(hass)
    events = async_capture_events(hass, EVENT_AVAILABLE)
    await _save(hass_client, watchlist=True)
    await _check(hass, entry, aioclient_mock)
    await _check(hass, entry, aioclient_mock, status=500)
    assert not messages
    await _check(hass, entry, aioclient_mock, "Netflix")
    await _check(hass, entry, aioclient_mock, "Netflix", "Disney Plus")
    assert [m["message"] for m in messages.values()] == ["„Film“ läuft jetzt bei Netflix."]
    assert [e.data["url"] for e in events] == ["/film-serien/movie/1"]


async def test_first_check_watched_titles_and_new_settings_are_silent(hass, hass_client, aioclient_mock, messages):
    entry = await _setup(hass, options={"services": ["Netflix"]})
    await _save(hass_client, watchlist=True)
    await _check(hass, entry, aioclient_mock, "Disney Plus")
    hass.config_entries.async_update_entry(entry, options={"services": ["Netflix", "Disney Plus"]})
    await hass.async_block_till_done()
    await _check(hass, entry, aioclient_mock, "Disney Plus")
    await _check(hass, entry, aioclient_mock)
    await _save(hass_client, watched=True)
    await _check(hass, entry, aioclient_mock, "Netflix")
    assert not messages


async def test_message_goes_to_the_phones_of_the_right_user(
    hass, hass_client, hass_admin_user, aioclient_mock, messages, monkeypatch
):
    entry = await _setup(hass)
    for name, user_id in (("mine", hass_admin_user.id), ("other", "someone")):
        phone = MockConfigEntry(domain="mobile_app", data={"user_id": user_id, "webhook_id": name})
        phone.add_to_hass(hass)
        phone.mock_state(hass, ConfigEntryState.LOADED)
    monkeypatch.setattr(watcher, "get_notify_service", lambda _hass, webhook_id: f"mobile_app_{webhook_id}")
    mine, other = (async_mock_service(hass, "notify", f"mobile_app_{n}") for n in ("mine", "other"))
    await _save(hass_client, watchlist=True)
    await _check(hass, entry, aioclient_mock)
    await _check(hass, entry, aioclient_mock, "Amazon Prime Video")
    assert [c.data["title"] for c in mine] == ["Now on Prime Video"]
    assert mine[0].data["data"]["url"] == "/film-serien/movie/1"
    assert not other and not messages


@pytest.mark.parametrize(("enabled", "calls"), [(True, 1), (False, 0)])
async def test_runs_once_a_day_unless_switched_off(hass, freezer, monkeypatch, enabled, calls):
    seen = []

    async def check(*args):
        seen.append(args)

    monkeypatch.setattr("custom_components.media_library.async_check_titles", check)
    monkeypatch.setattr("custom_components.media_library.randrange", lambda _end: 30)
    day = dt_util.now().replace(minute=30, second=31, microsecond=0) + timedelta(days=1)
    freezer.move_to(day.replace(hour=12))
    await _setup(hass, options={"notify": False, "notify_seasons": enabled})
    for hour in (16, 17, 18):
        freezer.move_to(day.replace(hour=hour))
        async_fire_time_changed(hass, day.replace(hour=hour))
        await hass.async_block_till_done()
    assert len(seen) == calls


async def test_new_season_is_announced_once_to_those_who_saw_the_series(hass, hass_client, aioclient_mock, messages):
    entry = await _setup(hass)
    data = hass.data[DOMAIN][entry.entry_id]
    client = await hass_client()

    async def check(*dates, status=200):
        aioclient_mock.clear_requests()
        seasons = [{"season_number": 0, "air_date": "2020-01-01"}]
        seasons += [{"season_number": i, "air_date": d} for i, d in enumerate(dates, 1)]
        for tmdb_id in (1, 2):
            aioclient_mock.get(f"{API}/tv/{tmdb_id}", status=status, json={
                "id": tmdb_id, "name": f"Serie {tmdb_id}", "seasons": seasons, "watch/providers": _on("Netflix"),
            })
        await watcher.async_check_titles(hass, data["tmdb"], data["library_store"], data["settings"])
        await hass.async_block_till_done()

    await client.post("/api/media_library/item/tv/1", json={"seasons": [1]})
    await client.post("/api/media_library/item/tv/2", json={"watchlist": True})
    await check("2020-01-01", "2999-01-01", None)
    await check(status=500)
    assert not messages
    await check("2020-01-01", "2021-01-01", None)
    await check("2020-01-01", "2021-01-01", None)
    assert [(m["title"], m["message"]) for m in messages.values()] == [
        ("New season: Serie 1", "Season 2 is out. The series is on Netflix.")
    ]
    data["settings"]["notify_seasons"] = False
    await check("2020-01-01", "2021-01-01", "2022-01-01")
    assert len(messages) == 1


@pytest.mark.parametrize(("bell", "expected"), [
    (True, ["Serie 1 (season 5): Netflix", "Serie 2 (season 3, 4, 5): Netflix"]),
    (False, ["“Serie 1 (season 5)” is now on Netflix."]),
])
async def test_seasons_that_arrive_are_announced_if_still_missing(hass, hass_client, aioclient_mock, messages, bell, expected):
    entry = await _setup(hass)
    data = hass.data[DOMAIN][entry.entry_id]
    client = await hass_client()

    async def check(**services):
        aioclient_mock.clear_requests()
        seasons = [{"season_number": i, "air_date": "2020-01-01"} for i in range(1, 6)]
        for tmdb_id in (1, 2, 3):
            aioclient_mock.get(f"{API}/tv/{tmdb_id}", json={
                # The series itself runs all the time, only seasons come and go.
                "id": tmdb_id, "name": f"Serie {tmdb_id}", "seasons": seasons, "watch/providers": _on("Netflix"),
                **{f"season/{i}/watch/providers": _on(*services.get(f"s{i}", [])) for i in range(1, 6)},
            })
        await watcher.async_check_titles(hass, data["tmdb"], data["library_store"], data["settings"])
        await hass.async_block_till_done()

    # Seen 1 to 3 and owns 4; perhaps the bell; nothing left to see.
    await client.post("/api/media_library/item/tv/1", json={"seasons": [1, 2, 3], "ownership": ["other"], "ownership_seasons": {"other": [4]}})
    if bell:
        await client.post("/api/media_library/item/tv/2", json={"notify": True})
    await client.post("/api/media_library/item/tv/3", json={"watched": True, "seasons": [1, 2, 3, 4, 5]})
    await check()
    assert not messages
    everything = {f"s{i}": ["Netflix"] for i in range(3, 6)}
    await check(**everything)
    await check(**everything)
    assert len(messages) == 1
    assert sorted(next(iter(messages.values()))["message"].splitlines()) == expected


async def test_the_bell_works_without_the_watchlist(hass, hass_client, aioclient_mock, messages):
    entry = await _setup(hass)
    await _save(hass_client, notify=True)
    await _check(hass, entry, aioclient_mock)
    await _check(hass, entry, aioclient_mock, "Netflix")
    assert [m["message"] for m in messages.values()] == ["“Film” is now on Netflix."]
