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
    await watcher.async_check_watchlists(hass, data["tmdb"], data["library_store"])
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
    assert [m["message"] for m in messages.values()] == ["„Film“ von deiner Merkliste läuft jetzt bei Netflix."]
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

    monkeypatch.setattr("custom_components.media_library.async_check_watchlists", check)
    monkeypatch.setattr("custom_components.media_library.randrange", lambda _end: 30)
    day = dt_util.now().replace(minute=30, second=31, microsecond=0) + timedelta(days=1)
    freezer.move_to(day.replace(hour=12))
    await _setup(hass, options={"notify": enabled})
    for hour in (16, 17, 18):
        freezer.move_to(day.replace(hour=hour))
        async_fire_time_changed(hass, day.replace(hour=hour))
        await hass.async_block_till_done()
    assert len(seen) == calls
