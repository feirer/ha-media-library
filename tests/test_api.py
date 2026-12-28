"""Tests for the API, settings, stored flags and reloading."""

import json
from pathlib import Path

import pytest
from homeassistant import config_entries
from homeassistant.components import frontend
from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

from custom_components.media_library.const import DOMAIN

API = "https://api.themoviedb.org/3"
VERSION = json.loads((Path(__file__).parents[1] / "custom_components/media_library/manifest.json").read_text())["version"]


PROVIDERS = {"results": [
    {"provider_id": 8, "provider_name": "Netflix"},
    {"provider_id": 1796, "provider_name": "Netflix Standard with Ads"},
    {"provider_id": 337, "provider_name": "Disney Plus"},
]}


def _on(*names):
    """Return provider data of a title streaming in Austria on the named services."""
    return {"results": {"AT": {"link": "https://tmdb/watch", "flatrate": [{"provider_name": n} for n in names]}}}


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations):
    """Let Home Assistant load this repository's integration."""


async def _setup(hass, region="AT", options=None):
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN, title="Media Library", data={"tmdb_api_key": "test", "region": region}, options=options or {}
    )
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
    assert items[0]["title"] == "TMDB 1"
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/movie/1", json={"id": 1, "title": "Film"})
    items = (await (await client.get("/api/media_library/items")).json())["items"]
    assert items[0]["title"] == "Film"


async def test_config_flow_checks_the_key(hass, aioclient_mock):
    assert await async_setup_component(hass, "http", {})
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    answers = {"tmdb_api_key": "test", "region": "DE", "language": "en"}
    for status, error in ((401, {"tmdb_api_key": "invalid_auth"}), (500, {"base": "cannot_connect"})):
        aioclient_mock.clear_requests()
        aioclient_mock.get(f"{API}/configuration", status=status)
        result = await hass.config_entries.flow.async_configure(flow["flow_id"], answers)
        assert result["errors"] == error
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/configuration", json={})
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], answers)
    assert result["type"] == "create_entry"
    assert result["data"] == answers

    entry = result["result"]
    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], {"tmdb_api_key": "new"})
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.data == {**answers, "tmdb_api_key": "new"}


async def test_reload_keeps_card_and_api(hass, hass_client):
    entry = await _setup(hass)
    assert entry.title == "WatchDB"
    client = await hass_client()
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert (await client.get("/media_library/media-library-card.js")).status == 200
    assert (await client.get(f"/media_library/{VERSION}/panel.js")).status == 200
    assert (await client.get(f"/media_library/{VERSION}/loader.js")).status == 200
    assert f"/media_library/{VERSION}/loader.js" in hass.data["frontend_extra_module_url"].urls
    assert (await client.get("/media_library/tmdb.svg")).status == 200
    assert (await client.get("/api/media_library/items")).status == 200
    assert "film-serien" in hass.data["frontend_panels"]
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert "film-serien" not in hass.data["frontend_panels"]
    assert not hass.data["frontend_extra_module_url"].urls


async def test_old_storage_is_upgraded(hass, hass_client, hass_storage, hass_admin_user, aioclient_mock):
    old = {"media_type": "movie", "watchlist": True, "watched": False}
    hass_storage["media_library.library"] = {"version": 1, "key": "media_library.library", "data": {"users": {
        hass_admin_user.id: {
            "movie:1": {**old, "tmdb_id": 1, "ownership": "blu_ray"},
            "movie:2": {**old, "tmdb_id": 2, "ownership": None},
        }
    }}}
    await _setup(hass)
    aioclient_mock.get(f"{API}/movie/1", json={"id": 1, "title": "A"})
    aioclient_mock.get(f"{API}/movie/2", json={"id": 2, "title": "B"})
    items = (await (await (await hass_client()).get("/api/media_library/items")).json())["items"]
    assert [i["flags"]["ownership"] for i in items] == [["blu_ray"], []]
    assert all(i["flags"]["watchlist"] and i["flags"]["watchlist_at"] is None and i["flags"]["seasons"] == [] for i in items)


async def test_flags_remember_when_they_were_set(hass, hass_client):
    await _setup(hass)
    client = await hass_client()

    async def save(**changes):
        return await (await client.post("/api/media_library/item/tv/1", json=changes)).json()

    first = await save(watchlist=True, ownership=["other", "blu_ray", "other"], seasons=[2, 1, 2])
    assert first["ownership"] == ["blu_ray", "other"]
    assert first["seasons"] == [1, 2]
    assert first["watchlist_at"] and first["watched_at"] is None
    assert (await save(watchlist=True))["watchlist_at"] == first["watchlist_at"]
    assert (await save(watchlist=False))["watchlist_at"] is None


async def test_only_watched_titles_have_a_rating(hass, hass_client):
    await _setup(hass)
    client = await hass_client()

    async def rating(**changes):
        return (await (await client.post("/api/media_library/item/movie/1", json=changes)).json())["rating"]

    assert await rating(rating="up") is None
    assert await rating(watched=True) is None
    assert await rating(rating="double_up") == "double_up"
    assert await rating(watchlist=True) == "double_up"
    assert await rating(rating=None) is None
    await rating(rating="down")
    assert await rating(watched=False) is None


@pytest.mark.parametrize("body", [
    {"ownership": "blu_ray"}, {"ownership": ["dvd"]}, {"watched": "yes"}, {"seasons": [0]}, {"tmdb_id": 5}, {"rating": 5}, [], None,
])
async def test_invalid_flags_are_rejected(hass, hass_client, body):
    await _setup(hass)
    response = await (await hass_client()).post("/api/media_library/item/movie/1", json=body)
    assert response.status == 400


async def test_series_details_for_the_title_page(hass, hass_client, aioclient_mock):
    await _setup(hass)
    aioclient_mock.get(f"{API}/tv/1", json={
        "id": 1, "name": "Serie", "genres": [{"id": 1, "name": "Drama"}],
        "seasons": [{"season_number": 0, "name": "Extras"}, {"season_number": 1, "name": "Staffel 1", "episode_count": 8, "air_date": "2020-01-01"}],
        "videos": {"results": [
            {"site": "YouTube", "type": "Trailer", "key": "english", "iso_639_1": "en", "official": True},
            {"site": "YouTube", "type": "Trailer", "key": "german", "iso_639_1": "de", "official": False},
        ]},
        "watch/providers": _on("Netflix Standard with Ads", "Unknown"),
        "similar": {"results": [{"id": 2, "name": "Andere"}]},
        "created_by": [{"id": 1, "name": "Erfinderin"}],
        "credits": {"crew": [{"name": "Regisseur", "job": "Director"}]},
    })
    item = await (await (await hass_client()).get("/api/media_library/item/tv/1")).json()
    assert [season["number"] for season in item["seasons"]] == [1]
    assert item["trailer"] == "german"
    assert item["makers"] == ["Erfinderin"]
    assert item["services"] == ["Netflix"]
    assert item["season_count"] == 1
    assert [(i["id"], i["media_type"]) for i in item["related"]] == [(2, "tv")]


async def test_collection_is_in_release_order(hass, hass_client, aioclient_mock):
    await _setup(hass)
    aioclient_mock.get(f"{API}/movie/1", json={"id": 1, "title": "Eins", "belongs_to_collection": {"id": 9, "name": "Reihe"}})
    aioclient_mock.get(f"{API}/collection/9", json={"parts": [
        {"id": 3, "title": "Drei", "release_date": ""}, {"id": 2, "title": "Zwei", "release_date": "2003-01-01"}, {"id": 1, "title": "Eins", "release_date": "2001-01-01"},
    ]})
    item = await (await (await hass_client()).get("/api/media_library/item/movie/1")).json()
    assert [part["id"] for part in item["collection"]["parts"]] == [1, 2, 3]


def _mock_discover(aioclient_mock, netflix, disney):
    """Answer one discover request per service, like TMDB does."""
    aioclient_mock.get(f"{API}/watch/providers/movie", json=PROVIDERS)
    aioclient_mock.get(f"{API}/genre/movie/list", json={"genres": [{"id": 18, "name": "Drama"}]})
    aioclient_mock.get(f"{API}/watch/providers/tv", json={"results": []})
    aioclient_mock.get(f"{API}/genre/tv/list", json={"genres": []})

    async def answer(method, url, data):
        ids = url.query["with_watch_providers"]
        return AiohttpClientMockResponse(method, url, json={"results": netflix if "8" in ids.split("|") else disney, "total_pages": 1})

    aioclient_mock.get(f"{API}/discover/movie", side_effect=answer)


async def test_discover_tags_services_and_filters(hass, hass_client, aioclient_mock):
    await _setup(hass)
    both = {"id": 1, "title": "Beide", "popularity": 5}
    _mock_discover(aioclient_mock, [both], [both, {"id": 2, "title": "Disney", "popularity": 9}])
    response = await (await hass_client()).get(
        "/api/media_library/discover?genre=Drama&from=2020-01-01&to=2099-12-31&min_rating=7"
    )
    results = (await response.json())["results"]
    assert [(i["id"], i["services"]) for i in results] == [(2, ["Disney Plus"]), (1, ["Netflix", "Disney Plus"])]
    query = next(url.query for _, url, _, _ in aioclient_mock.mock_calls if url.path.endswith("/discover/movie"))
    assert query["with_watch_providers"] == "8|1796"
    assert query["with_genres"] == "18"
    assert query["primary_release_date.lte"] < "2099"


@pytest.mark.parametrize("query", ["type=person", "sort=x", "services=Unknown", "min_rating=a", "from=2020", "page=a"])
async def test_discover_rejects_bad_filters(hass, hass_client, query):
    await _setup(hass)
    assert (await (await hass_client()).get(f"/api/media_library/discover?{query}")).status == 400


async def test_home_suggests_only_watchable_unwatched_titles(hass, hass_client, aioclient_mock):
    await _setup(hass)
    client = await hass_client()
    _mock_discover(aioclient_mock, [{"id": 50, "title": "Beliebt"}], [])
    aioclient_mock.get(f"{API}/movie/4/recommendations", json={"results": [{"id": 60, "title": "Empfohlen"}]})
    for tmdb_id, service, flags in (
        (1, "Netflix", {"watchlist": True}),
        (2, "Unknown", {"watchlist": True}),
        (3, "Unknown", {"watchlist": True, "ownership": ["blu_ray"]}),
        (4, "Netflix", {"watchlist": True, "watched": True}),
    ):
        aioclient_mock.get(f"{API}/movie/{tmdb_id}", json={"id": tmdb_id, "title": f"Film {tmdb_id}", "watch/providers": _on(service)})
        await client.post(f"/api/media_library/item/movie/{tmdb_id}", json=flags)
    home = await (await client.get("/api/media_library/home")).json()
    assert home["from_watchlist"] is True
    assert {i["id"] for i in home["suggestions"]} == {1, 3}
    assert {r["id"]: [i["id"] for i in r["items"]] for r in home["rows"]} == {
        "watchlist": [3, 1], "popular": [50], "new": [50], "similar": [60],
    }
    again = await (await client.get("/api/media_library/home")).json()
    assert again["suggestions"] == home["suggestions"]


async def test_home_with_empty_watchlist_suggests_popular_titles(hass, hass_client, aioclient_mock):
    await _setup(hass)
    _mock_discover(aioclient_mock, [{"id": 50, "title": "Beliebt"}], [])
    aioclient_mock.get(f"{API}/movie/50", json={"id": 50, "title": "Beliebt", "runtime": 90, "genres": [], "watch/providers": _on("Netflix")})
    home = await (await (await hass_client()).get("/api/media_library/home")).json()
    assert home["from_watchlist"] is False
    assert home["suggestions"][0]["runtime"] == 90


async def test_home_without_tmdb_reports_the_failure(hass, hass_client, aioclient_mock):
    await _setup(hass)
    for media_type in ("movie", "tv"):
        aioclient_mock.get(f"{API}/watch/providers/{media_type}", exc=TimeoutError)
    assert (await (await hass_client()).get("/api/media_library/home")).status == 502


async def test_availability_skips_titles_that_fail(hass, hass_client, aioclient_mock):
    await _setup(hass)
    aioclient_mock.get(f"{API}/movie/1", json={"id": 1, "title": "A", "watch/providers": _on("Netflix")})
    aioclient_mock.get(f"{API}/tv/2", status=404)
    client = await hass_client()
    response = await client.get("/api/media_library/availability?ids=movie:1,tv:2")
    assert await response.json() == {"movie:1": ["Netflix"]}
    assert (await client.get("/api/media_library/availability?ids=person:1")).status == 400


async def test_options_change_services_and_tvs(hass, hass_client, aioclient_mock):
    entry = await _setup(hass)
    hass.states.async_set("media_player.tv", "on", {"friendly_name": "Wohnzimmer"})
    for media_type in ("movie", "tv"):
        aioclient_mock.get(f"{API}/genre/{media_type}/list", json={"genres": [{"id": 1, "name": "Drama"}]})
        aioclient_mock.get(f"{API}/watch/providers/{media_type}", json=PROVIDERS)

    async def change(step, answers):
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        form = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": step})
        result = await hass.config_entries.options.async_configure(flow["flow_id"], answers)
        assert result["type"] == "create_entry"
        await hass.async_block_till_done()
        return form["data_schema"].schema

    await change("region", {"region": "DE", "language": "en"})
    form = await change("services", {"services": ["Netflix", "Joyn", "WOW"]})
    # Chosen and usual services stay available; plans with ads are part of their service.
    assert [o["value"] for o in form["services"].config["options"]] == ["Disney Plus", "Netflix", "Amazon Prime Video"]
    await change("notifications", {"notify": False, "notify_seasons": True, "notify_time": "09:30:00"})
    await change("tvs", {
        "tvs": ["media_player.tv"], "default_tv": "media_player.tv",
        "movie_night": {}, "lg_apps": {"Joyn": "Joyn TV"}, "android_links": {"Joyn": "https://joyn.example"},
    })
    # A cleared field is really cleared, the other groups stay.
    await change("tvs", {
        "tvs": ["media_player.tv"], "movie_night": {"media_player.tv": "script.kino"},
        "lg_apps": {"Joyn": "Joyn TV"}, "android_links": {},
    })
    assert entry.options == {
        "region": "DE", "language": "en", "services": ["Netflix", "Joyn", "WOW"], "notify": False,
        "notify_seasons": True, "notify_time": "09:30:00", "movie_night": {"media_player.tv": "script.kino"},
        "tvs": ["media_player.tv"], "lg_apps": {"Joyn": "Joyn TV"}, "android_links": {},
    }
    assert hass.data["frontend_panels"]["film-serien"].sidebar_title == "WatchDB"
    config = await (await (await hass_client()).get("/api/media_library/config")).json()
    assert config["services"] == [
        {"name": "Netflix", "label": "Netflix", "app": "Netflix", "link": "netflix://", "titles": True},
        {"name": "Joyn", "label": "Joyn", "app": "Joyn TV", "link": None, "titles": False},
        {"name": "WOW", "label": "WOW", "app": None, "link": None, "titles": False},
    ]
    assert config["tvs"] == [{"entity_id": "media_player.tv", "name": "Wohnzimmer", "platform": None, "movie_night": None}]
    assert config["genres"] == {"movie": ["Drama"], "tv": ["Drama"]}


async def test_tv_user_shares_the_chosen_library(hass, hass_client, hass_admin_user, aioclient_mock):
    owner = await hass.auth.async_create_user("Owner")
    entry = await _setup(hass, options={"tv_user": hass_admin_user.id, "tv_library": owner.id})
    for media_type in ("movie", "tv"):
        aioclient_mock.get(f"{API}/genre/{media_type}/list", status=500)
    client = await hass_client()
    assert (await (await client.get("/api/media_library/config")).json())["tv_user"] is True
    await client.post("/api/media_library/item/movie/1", json={"watchlist": True})
    store = hass.data[DOMAIN][entry.entry_id]["library_store"]
    assert store.get_item(owner.id, "movie", 1)["watchlist"]
    assert store.get_items(hass_admin_user.id) == []

    # Everybody else keeps their own library.
    hass.config_entries.async_update_entry(entry, options={"tv_user": owner.id, "tv_library": hass_admin_user.id})
    await hass.async_block_till_done()
    client = await hass_client()
    assert (await (await client.get("/api/media_library/config")).json())["tv_user"] is False
    aioclient_mock.get(f"{API}/movie/1", json={"id": 1, "title": "Film"})
    assert (await (await client.get("/api/media_library/items")).json())["items"] == []


async def test_tvs_default_to_supported_players_named_by_area(hass, hass_client, aioclient_mock):
    entry = await _setup(hass)
    for media_type in ("movie", "tv"):
        aioclient_mock.get(f"{API}/genre/{media_type}/list", status=500)
    entities = er.async_get(hass)
    tv = entities.async_get_or_create("media_player", "webostv", "1")
    entities.async_get_or_create("media_player", "cast", "2")
    stick = entities.async_get_or_create("media_player", "androidtv_remote", "3")
    area_id = ar.async_get(hass).async_create("Schlafzimmer").id
    for entity_id in (tv.entity_id, stick.entity_id):
        entities.async_update_entity(entity_id, area_id=area_id)
    hass.states.async_set(stick.entity_id, "on", {"friendly_name": "Google TV"})
    hass.states.async_set("scene.kino", "unknown")
    hass.data[DOMAIN][entry.entry_id]["settings"]["movie_night"] = {
        tv.entity_id: "scene.kino", stick.entity_id: "script.deleted",
    }
    config = await (await (await hass_client()).get("/api/media_library/config")).json()
    assert config["tvs"] == [
        {"entity_id": tv.entity_id, "name": "Schlafzimmer", "platform": "webostv", "movie_night": "scene.kino"},
        {"entity_id": stick.entity_id, "name": "Schlafzimmer · Google TV", "platform": "androidtv_remote", "movie_night": None},
    ]
    assert config["genres"] == {"movie": [], "tv": []}


async def test_person_lists_each_title_once_without_talk_shows(hass, hass_client, aioclient_mock):
    await _setup(hass)
    client = await hass_client()
    await client.post("/api/media_library/item/movie/1", json={"watched": True})
    film = {"id": 1, "media_type": "movie", "title": "Film", "vote_count": 10}
    aioclient_mock.get(f"{API}/person/5", json={
        "id": 5, "name": "Person", "biography": "", "birthday": "1980-01-01",
        "translations": {"translations": [{"iso_639_1": "en", "data": {"biography": "Actor."}}]},
        "combined_credits": {"cast": [
            film, {**film, "character": "Zwilling"},
            {"id": 1, "media_type": "tv", "name": "Serie", "vote_count": 90},
            {"id": 2, "media_type": "tv", "name": "Talk", "vote_count": 999, "genre_ids": [10767]},
        ]},
    })
    person = await (await client.get("/api/media_library/person/5")).json()
    assert person["biography"] == "Actor."
    assert [(t["media_type"], t["title"], t["flags"]["watched"]) for t in person["titles"]] == [
        ("tv", "Serie", False), ("movie", "Film", True),
    ]
    assert (await client.get("/api/media_library/person/abc")).status == 404


async def test_page_starts_next_to_a_dashboard_named_media_library(hass):
    assert await async_setup_component(hass, "frontend", {})
    frontend.async_register_built_in_panel(hass, "lovelace", frontend_url_path="media-library")
    await _setup(hass)
    assert {"media-library", "film-serien"} <= set(hass.data["frontend_panels"])


async def test_a_change_can_be_taken_back(hass, hass_client):
    await _setup(hass)
    client = await hass_client()

    async def save(**changes):
        response = await client.post("/api/media_library/item/movie/1", json=changes)
        return await response.json() if response.status == 200 else response.status

    old = "2020-01-01T10:00:00+00:00"
    tip = {"text": "Schau das", "from": None, "at": old}
    assert (await save(watchlist=True))["watchlist_at"] > old
    await save(watchlist=False)
    saved = await save(watchlist=True, watchlist_at=old, tip=tip)
    assert (saved["watchlist"], saved["watchlist_at"], saved["tip"]) == (True, old, tip)
    assert await save(watchlist_at="gestern") == 400
    assert await save(tip={"text": "x"}) == 400
