"""Tests for the hint that an update waits for a restart."""

from datetime import timedelta

import pytest
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed, async_mock_service

from custom_components.media_library import restart
from custom_components.media_library.const import DOMAIN
from test_api import API, VERSION, _custom_integrations, _setup  # noqa: F401

CONFIG = "/api/media_library/config"


@pytest.fixture
def installed(monkeypatch, aioclient_mock):
    """Pretend that another version is on disk."""
    for media_type in ("movie", "tv"):
        aioclient_mock.get(f"{API}/genre/{media_type}/list", json={"genres": []})
    return lambda version: monkeypatch.setattr(restart, "_installed_version", lambda: version)


def _issue(hass):
    return ir.async_get(hass).async_get_issue(DOMAIN, restart.ISSUE_ID)


async def test_the_version_on_disk_is_read():
    assert restart._installed_version() == VERSION


async def test_an_update_is_noticed_without_opening_the_page(hass, installed):
    await _setup(hass)
    installed("99.0.0")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=6))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert _issue(hass).translation_placeholders == {"version": "99.0.0"}


async def test_the_page_tells_administrators(hass, hass_client, hass_read_only_access_token, installed):
    await _setup(hass)
    client, guest = await hass_client(), await hass_client(hass_read_only_access_token)

    async def waiting(who):
        return (await (await who.get(CONFIG)).json())["waiting_version"]

    assert await waiting(client) is None
    installed("99.0.0")
    assert (await waiting(client), await waiting(guest)) == ("99.0.0", None)
    # Half-copied files say nothing; the old version coming back settles it.
    installed(None)
    assert await waiting(client) is None and _issue(hass)
    installed(VERSION)
    assert await waiting(client) is None and _issue(hass) is None


async def test_the_repair_restarts_only_after_a_confirmation(hass, hass_client, installed):
    await _setup(hass)
    assert await async_setup_component(hass, "repairs", {})
    calls = async_mock_service(hass, "homeassistant", "restart")
    client = await hass_client()
    installed("99.0.0")
    await client.get(CONFIG)
    url = "/api/repairs/issues/fix"
    flow = await (await client.post(url, json={"handler": DOMAIN, "issue_id": restart.ISSUE_ID})).json()
    assert (flow["step_id"], flow["description_placeholders"], calls) == ("confirm", {"version": "99.0.0"}, [])
    result = await (await client.post(f"{url}/{flow['flow_id']}", json={})).json()
    await hass.async_block_till_done()
    assert (result["type"], len(calls)) == ("create_entry", 1)
