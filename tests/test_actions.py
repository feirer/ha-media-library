"""Tests for the actions assistants use."""

import pytest
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError, Unauthorized

from custom_components.media_library.const import DOMAIN

from test_api import API, _custom_integrations, _on, _setup  # noqa: F401


async def _run(hass, action, data, user=None):
    context = Context(user_id=user.id) if user else Context()
    return await hass.services.async_call(DOMAIN, action, data, blocking=True, return_response=True, context=context)


async def test_find_save_and_recommend(hass, hass_client, hass_admin_user, aioclient_mock):
    await _setup(hass)
    aioclient_mock.get(f"{API}/search/multi", json={"results": [{"id": 1, "media_type": "movie"}, {"id": 5, "media_type": "person"}]})
    aioclient_mock.get(f"{API}/movie/1", json={"id": 1, "title": "Dune", "release_date": "2021-09-15", "watch/providers": _on("Disney Plus")})
    aioclient_mock.get(f"{API}/movie/2", status=404)
    found = (await _run(hass, "search", {"query": "Dune"}, hass_admin_user))["titles"]
    assert [(t["tmdb_id"], t["title"], t["year"], t["services"], t["watchlist"]) for t in found] == [(1, "Dune", "2021", ["Disney+"], False)]

    title = {"media_type": "movie", "tmdb_id": 1}
    saved = await _run(hass, "update_title", {**title, "tip": " Great pictures ", "tip_from": "Jasper"}, hass_admin_user)
    assert (saved["tip"]["text"], saved["tip"]["from"]) == ("Great pictures", "Jasper")
    assert len((await _run(hass, "get_titles", {"list": "tips"}, hass_admin_user))["titles"]) == 1
    for media_type in ("movie", "tv"):
        aioclient_mock.get(f"{API}/watch/providers/{media_type}", status=500)
    client = await hass_client()
    home = await (await client.get("/api/media_library/home")).json()
    assert [(r["id"], r["items"][0]["flags"]["tip"]["from"]) for r in home["rows"]] == [("tips", "Jasper")]

    # The page can dismiss a tip, but not write one.
    url = "/api/media_library/item/movie/1"
    assert (await client.post(url, json={"tip": {"text": "x"}})).status == 400
    assert (await (await client.post(url, json={"tip": None})).json())["tip"] is None
    await _run(hass, "update_title", {**title, "watchlist": True}, hass_admin_user)
    assert (await _run(hass, "get_titles", {"list": "watchlist"}, hass_admin_user))["titles"][0]["title"] == "Dune"

    with pytest.raises(HomeAssistantError):
        await _run(hass, "update_title", {"media_type": "movie", "tmdb_id": 2, "watchlist": True}, hass_admin_user)
    with pytest.raises(ServiceValidationError):
        await _run(hass, "update_title", title, hass_admin_user)


async def test_only_administrators_and_automations_reach_another_library(hass, hass_admin_user, hass_read_only_user):
    await _setup(hass)
    hass.states.async_set("person.patrick", "home", {"user_id": hass_admin_user.id})
    hass.states.async_set("person.guest", "home", {"user_id": hass_read_only_user.id})
    data = {"list": "watchlist", "person": "person.patrick"}
    assert await _run(hass, "get_titles", data) == {"titles": []}
    assert await _run(hass, "get_titles", {**data, "person": "person.guest"}, hass_admin_user) == {"titles": []}
    with pytest.raises(Unauthorized):
        await _run(hass, "get_titles", data, hass_read_only_user)
    for wrong in ({"list": "watchlist"}, {**data, "person": "person.nobody"}):
        with pytest.raises(ServiceValidationError):
            await _run(hass, "get_titles", wrong)
