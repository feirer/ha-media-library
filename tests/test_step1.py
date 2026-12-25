"""Regression tests for series details, region, the saved list and reloading."""

import pytest
from homeassistant import config_entries
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.media_library.const import DOMAIN

API = "https://api.themoviedb.org/3"


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations):
    """Let Home Assistant load this repository's integration."""


async def _setup(hass, region="AT"):
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={"tmdb_api_key": "test", "region": region})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.mark.parametrize(("run_time", "expected"), [([], None), ([45, 50], 45)])
async def test_series_details_runtime(hass, hass_client, aioclient_mock, run_time, expected):
    await _setup(hass)
    aioclient_mock.get(f"{API}/tv/1", json={"id": 1, "name": "Serie", "episode_run_time": run_time})
    response = await (await hass_client()).get("/api/media_library/item/tv/1")
    assert response.status == 200
    assert (await response.json())["runtime"] == expected


async def test_configured_region_selects_providers(hass, hass_client, aioclient_mock):
    await _setup(hass, region="DE")
    results = {"AT": {"link": "at"}, "DE": {"link": "de"}}
    aioclient_mock.get(f"{API}/movie/1", json={"id": 1, "title": "Film", "watch/providers": {"results": results}})
    response = await (await hass_client()).get("/api/media_library/item/movie/1")
    assert (await response.json())["providers"] == {"link": "de"}


async def test_saved_list_is_cached_but_flags_stay_current(hass, hass_client, aioclient_mock):
    await _setup(hass)
    client = await hass_client()
    aioclient_mock.get(f"{API}/movie/1", json={"id": 1, "title": "Film"})
    await client.post("/api/media_library/item/movie/1", json={"watchlist": True})
    await client.get("/api/media_library/items")
    await client.post("/api/media_library/item/movie/1", json={"watched": True})
    items = (await (await client.get("/api/media_library/items")).json())["items"]
    assert items[0]["title"] == "Film"
    assert items[0]["flags"]["watched"] is True
    assert aioclient_mock.call_count == 1


async def test_failed_lookup_is_not_cached(hass, hass_client, aioclient_mock):
    await _setup(hass)
    client = await hass_client()
    await client.post("/api/media_library/item/movie/1", json={"watchlist": True})
    aioclient_mock.get(f"{API}/movie/1", status=500)
    items = (await (await client.get("/api/media_library/items")).json())["items"]
    assert items[0]["title"] == "Nicht verfügbar"
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/movie/1", json={"id": 1, "title": "Film"})
    items = (await (await client.get("/api/media_library/items")).json())["items"]
    assert items[0]["title"] == "Film"


async def test_config_flow_stores_region(hass):
    assert await async_setup_component(hass, "http", {})
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"tmdb_api_key": "test", "region": "DE"}
    )
    assert result["type"] == "create_entry"
    assert result["data"]["region"] == "DE"


async def test_reload_keeps_card_and_api(hass, hass_client):
    entry = await _setup(hass)
    client = await hass_client()
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert (await client.get("/media_library/media-library-card.js")).status == 200
    assert (await client.get("/api/media_library/items")).status == 200
