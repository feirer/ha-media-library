"""Tests for the optional import from VOD Tracker."""

import json
from datetime import timedelta

import pytest
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError, Unauthorized
from homeassistant.util import dt as dt_util

from custom_components.media_library.const import DOMAIN

from test_actions import _run
from test_api import API, _custom_integrations, _setup  # noqa: F401

VOD = "https://vod.example.com/api/integrations/watchdb"
TOKEN = "secret-token"
OPTIONS = {"vod_enabled": True, "vod_url": "https://vod.example.com/", "vod_token": TOKEN}
MOVIE = {"id": 1, "title": "Dune", "release_date": "2021-09-15"}
SERIES = {"id": 2, "name": "Dark", "first_air_date": "2017-12-01", "seasons": [
    {"season_number": 0, "episode_count": 1, "air_date": "2017-01-01"},
    {"season_number": 1, "episode_count": 2, "air_date": "2017-12-01"},
    {"season_number": 2, "episode_count": 1, "air_date": "2019-06-21"},
]}


def _ago(**delta):
    return (dt_util.utcnow() - timedelta(**delta)).isoformat()


def _play(content, tmdb=None, *, episode=None, completed=True, ended=None, provider="netflix", **more):
    """Return a history session and the library entry that belongs to it."""
    season, number = episode or (None, None)
    shared = {
        "provider": provider, "providerContentId": content, "mediaType": "episode" if episode else "movie",
        "title": f"Title {content}", "showTitle": "Show" if episode else None,
        "seasonNumber": season, "episodeNumber": number, "completed": completed,
    }
    session = {**shared, "id": 1, "profileId": "private-profile", "endedAt": ended or _ago(days=1), "endProgress": 97, **more}
    artwork = {"tmdbId": tmdb, "tmdbType": "tv" if episode else "movie", "runtimeSeconds": None} if tmdb else None
    return session, {**shared, "artwork": artwork}


def _serve(mock, *plays, history=None):
    mock.clear_requests()
    mock.get(f"{API}/movie/1", json=MOVIE)
    mock.get(f"{API}/tv/2", json=SERIES)
    mock.get(f"{API}/movie/404", status=404)
    mock.get(f"{VOD}/history", json=[p[0] for p in plays] if history is None else history)
    mock.get(f"{VOD}/library", json={"items": [p[1] for p in plays]})


@pytest.fixture
async def vod(hass):
    """Set up WatchDB with VOD Tracker."""
    return await _setup(hass, options=OPTIONS)


def _library(hass, entry):
    return hass.data[DOMAIN][entry.entry_id]["library_store"]


async def test_off_unless_enabled(hass, hass_admin_user):
    await _setup(hass)
    with pytest.raises(ServiceValidationError, match="turned off"):
        await _run(hass, "vod_tracker_sync", {}, hass_admin_user)


async def test_settings(hass, aioclient_mock, caplog):
    entry = await _setup(hass, options={"region": "DE"})

    async def save(**values):
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        flow = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "vod_tracker"})
        assert TOKEN not in str([(key.description, key.default) for key in flow["data_schema"].schema])
        result = await hass.config_entries.options.async_configure(flow["flow_id"], {"vod_enabled": True, "vod_days": 30, **values})
        await hass.async_block_till_done()
        return result

    url = {"vod_url": "https://vod.example.com"}
    assert (await save(vod_url="http://vod.example.com", vod_token=TOKEN))["errors"] == {"vod_url": "https_required"}
    assert (await save(**url))["errors"] == {"vod_token": "token_required"}
    for answer, error in (({"status": 401}, {"vod_token": "vod_invalid_auth"}), ({"status": 404}, {"base": "vod_cannot_connect"})):
        aioclient_mock.clear_requests()
        aioclient_mock.get(f"{VOD}/library", **answer)
        result = await save(**url, vod_token=TOKEN)
        assert result["errors"] == error
        assert TOKEN not in str([key.description for key in result["data_schema"].schema])
    assert entry.options == {"region": "DE"}

    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{VOD}/library", json=[])
    await save(**url, vod_token=f" {TOKEN} ")
    saved = {"region": "DE", "vod_enabled": True, "vod_days": 30, **url, "vod_token": TOKEN}
    assert entry.options == saved
    # An empty field keeps the token, also while the import is turned off.
    await save(**url, vod_enabled=False, vod_days=7)
    assert entry.options == {**saved, "vod_enabled": False, "vod_days": 7}
    assert TOKEN not in caplog.text


async def test_preview_changes_nothing_and_sync_can_be_repeated(hass, hass_admin_user, aioclient_mock, hass_storage, vod):
    library, user = _library(hass, vod), hass_admin_user.id
    ended = _ago(days=2)
    _serve(aioclient_mock, _play("m", 1, ended=ended), _play("e1", 2, episode=(1, 1)), _play("e2", 2, episode=(1, 2), provider="prime"))

    preview = await _run(hass, "vod_tracker_preview", {}, hass_admin_user)
    assert [(c["title"], c["set"]) for c in preview["changes"]] == [("Dune", {"watched": True}), ("Dark", {"seasons": [1]})]
    assert (len(preview["new_events"]), preview["written"], preview["limit_reached"]) == (3, False, False)
    assert preview["profiles"] == {"netflix": 1, "prime": 1}
    assert library.get_items(user) == []
    assert f"{DOMAIN}.vod_tracker" not in hass_storage
    # Ids of profiles and content are personal and stay out of the answer.
    assert "private-profile" not in json.dumps(preview) and "providerContentId" not in json.dumps(preview)

    synced = await _run(hass, "vod_tracker_sync", {}, hass_admin_user)
    assert synced == {**preview, "written": True}
    movie = library.get_item(user, "movie", 1)
    assert (movie["watched"], movie["watched_at"], movie["watchlist"]) == (True, ended, False)
    assert (library.get_item(user, "tv", 2)["seasons"], library.get_item(user, "tv", 2)["watched"]) == ([1], False)
    events = hass_storage[f"{DOMAIN}.vod_tracker"]["data"]["users"][user]
    assert [(e["source"], e["provider"], e["season"], e["episode"]) for e in events] == [
        ("vod_tracker", "netflix", None, None), ("vod_tracker", "netflix", 1, 1), ("vod_tracker", "prime", 1, 2),
    ]
    assert "private-profile" not in json.dumps(hass_storage)

    again = await _run(hass, "vod_tracker_sync", {}, hass_admin_user)
    assert (again["changes"], again["new_events"], again["conflicts"]) == ([], [], [])
    assert len(hass_storage[f"{DOMAIN}.vod_tracker"]["data"]["users"][user]) == 3


async def test_episodes_add_up_over_several_syncs(hass, hass_admin_user, aioclient_mock, vod):
    library, user = _library(hass, vod), hass_admin_user.id
    _serve(aioclient_mock, _play("e1", 2, episode=(1, 1)), _play("s2", 2, episode=(2, 1)))
    await _run(hass, "vod_tracker_sync", {}, hass_admin_user)
    assert library.get_item(user, "tv", 2)["seasons"] == [2]
    _serve(aioclient_mock, _play("e2", 2, episode=(1, 2)))
    await _run(hass, "vod_tracker_sync", {}, hass_admin_user)
    item = library.get_item(user, "tv", 2)
    assert (item["seasons"], item["watched"]) == ([1, 2], True)


async def test_a_running_season_is_not_finished(hass, hass_admin_user, aioclient_mock, vod):
    _serve(aioclient_mock, _play("s2", 3, episode=(2, 1)))
    aioclient_mock.get(f"{API}/tv/3", json={**SERIES, "id": 3, "next_episode_to_air": {"season_number": 2}})
    result = await _run(hass, "vod_tracker_preview", {}, hass_admin_user)
    assert (len(result["new_events"]), result["changes"]) == (1, [])


async def test_marks_made_by_hand_win(hass, hass_admin_user, aioclient_mock, vod):
    library, user = _library(hass, vod), hass_admin_user.id
    plays = _play("m", 1), _play("e1", 2, episode=(1, 1)), _play("e2", 2, episode=(1, 2)), _play("s2", 2, episode=(2, 1))
    _serve(aioclient_mock, *plays)
    # Saved for later is no objection, and stays; a removed mark is one, even next to other marks.
    await library.async_save_item(user, "movie", 1, {"watchlist": True, "ownership": ["blu_ray"]})
    await library.async_save_item(user, "tv", 2, {"watchlist": True, "seasons": [1]})
    await library.async_save_item(user, "tv", 2, {"seasons": []})
    result = await _run(hass, "vod_tracker_sync", {}, hass_admin_user)
    assert [c["not_changed"] for c in result["conflicts"]] == [{"seasons": [1]}]
    movie, series = library.get_item(user, "movie", 1), library.get_item(user, "tv", 2)
    assert (movie["watched"], movie["watchlist"], movie["ownership"]) == (True, True, ["blu_ray"])
    assert (series["seasons"], series["watched"], series["watchlist"]) == ([2], False, True)

    # Removing an imported mark is final too, until it is set by hand again.
    await library.async_save_item(user, "movie", 1, {"watched": False})
    result = await _run(hass, "vod_tracker_sync", {}, hass_admin_user)
    assert {"watched": True} in [c["not_changed"] for c in result["conflicts"]]
    assert library.get_item(user, "movie", 1)["watched"] is False
    await library.async_save_item(user, "movie", 1, {"watched": True})
    assert library.get_item(user, "movie", 1)["cleared"] == []


async def test_marks_removed_before_they_were_remembered(hass, hass_admin_user, aioclient_mock, vod):
    library, user = _library(hass, vod), hass_admin_user.id
    await library.async_save_item(user, "movie", 1, {"watched": False})
    await library.async_save_item(user, "tv", 2, {"watched": False})
    _serve(aioclient_mock, _play("m", 1), _play("s2", 2, episode=(2, 1)))
    result = await _run(hass, "vod_tracker_sync", {}, hass_admin_user)
    assert (result["changes"], len(result["conflicts"])) == ([], 2)


async def test_unclear_titles_are_only_listed(hass, hass_admin_user, aioclient_mock, vod):
    no_id, two_ids, other = _play("a"), _play("b", 1), _play("b", 7)
    wrong_type = _play("c", 1, mediaType="episode")
    gone, undated, unnumbered = _play("d", 404), _play("e", 1, endedAt=None), _play("f", 2, episode=(1, None))
    unfinished, half, old = _play("g", completed=False, endProgress=40), _play("h"), _play("i", 1, ended=_ago(days=40))
    text_id = _play("j", "1")
    plays = no_id, two_ids, other, wrong_type, gone, undated, unnumbered, unfinished, old, text_id
    _serve(aioclient_mock, *plays, history=[p[0] for p in plays if p is not other] + [half[0]] * 2)
    result = await _run(hass, "vod_tracker_sync", {}, hass_admin_user)
    assert sorted((r["title"][-1], r["reason"]) for r in result["review"]) == [
        ("a", "no_tmdb_id"), ("b", "several_tmdb_ids"), ("c", "type_differs"), ("d", "tmdb_lookup_failed"),
        ("e", "no_date"), ("f", "no_tmdb_id"), ("h", "no_tmdb_id"), ("j", "no_tmdb_id"),
    ]
    assert [(p["title"], p["progress"]) for p in result["in_progress"]] == [("Title g", 40)]
    assert (result["changes"], result["new_events"]) == ([], [])
    assert _library(hass, vod).get_items(hass_admin_user.id) == []


async def test_started_titles(hass, hass_client, aioclient_mock, vod):
    half = {"completed": False, "endProgress": 40}
    # The film is listed twice at the service: finished as one entry, stopped as the other.
    _serve(aioclient_mock, _play("a", 1), _play("b", 1, **half), _play("c", 2, episode=(1, 2), **half),
           _play("d", **half), _play("e", 404, **half))
    page = await (await (await hass_client()).get("/api/media_library/history")).json()
    assert [(p["title"], p["tmdb_id"], p.get("id"), p["episode"]) for p in page["in_progress"]] == [
        ("Dark", 2, 2, 2), ("Title d", None, None, None), ("Title e", None, None, None),
    ]
    assert [t["title"] for t in page["played"]] == ["Dune"]


async def test_hidden_titles(hass, hass_client, hass_admin_user, aioclient_mock, vod):
    """A started title and a series with a single episode can be hidden and shown again."""
    _serve(aioclient_mock, _play("a", 1, completed=False, endProgress=40), _play("c", 2, episode=(1, 1)))
    client, url = await hass_client(), "/api/media_library/history"

    async def choose(take):
        titles = [{"media_type": "movie", "tmdb_id": 1, "take": take}, {"media_type": "tv", "tmdb_id": 2, "take": take}]
        assert (await client.post(url, json={"titles": titles})).status == 200
        page = await (await client.get(url)).json()
        return [[t["title"] for t in page[part]] for part in ("in_progress", "played", "skipped")]

    assert await choose(False) == [[], [], ["Dark", "Dune"]]
    assert await choose(True) == [["Dune"], ["Dark"], []]
    assert _library(hass, vod).get_items(hass_admin_user.id) == []


async def test_requests_and_limit(hass, hass_admin_user, aioclient_mock, vod):
    _serve(aioclient_mock, history=[_play("m", completed=False)[0]] * 500)
    assert (await _run(hass, "vod_tracker_preview", {}, hass_admin_user))["limit_reached"] is True
    calls = [call for call in aioclient_mock.mock_calls if call[1].host == "vod.example.com"]
    assert len(calls) == 2
    for method, url, _data, headers in calls:
        assert (method, url.scheme, url.query["limit"], headers) == ("GET", "https", "500", {"Authorization": f"Bearer {TOKEN}"})
        assert TOKEN not in str(url)


@pytest.mark.parametrize(("answer", "message"), [
    ({"status": 401}, "rejected the token"), ({"status": 307}, "failed .307"), ({"status": 500}, "failed .500"),
    ({"text": "<html>"}, "unexpected answer"), ({"json": {"error": "x"}}, "unexpected answer"),
    ({"exc": TimeoutError()}, "not reachable"),
])
async def test_errors_do_not_show_the_token(hass, hass_admin_user, aioclient_mock, caplog, vod, answer, message):
    aioclient_mock.get(f"{VOD}/history", **answer)
    aioclient_mock.get(f"{VOD}/library", json=[])
    with pytest.raises(HomeAssistantError, match=message) as error:
        await _run(hass, "vod_tracker_sync", {}, hass_admin_user)
    assert TOKEN not in str(error.value) + caplog.text
    assert _library(hass, vod).get_items(hass_admin_user.id) == []


async def test_only_for_administrators(hass, hass_admin_user, hass_read_only_user, aioclient_mock, vod):
    with pytest.raises(Unauthorized):
        await _run(hass, "vod_tracker_preview", {}, hass_read_only_user)
    hass.states.async_set("person.guest", "home", {"user_id": hass_read_only_user.id})
    _serve(aioclient_mock, _play("m", 1))
    await _run(hass, "vod_tracker_sync", {"person": "person.guest"}, hass_admin_user)
    assert _library(hass, vod).get_item(hass_read_only_user.id, "movie", 1)["watched"] is True
    assert _library(hass, vod).get_items(hass_admin_user.id) == []


async def test_the_page_shows_assigns_and_imports(hass, hass_client, hass_admin_user, aioclient_mock, vod):
    unknown = _play("e", episode=(2, 1)), _play("x", episode=(1, 1), completed=False)
    _serve(aioclient_mock, _play("m", 1), *unknown)
    for media_type in ("movie", "tv"):
        aioclient_mock.get(f"{API}/genre/{media_type}/list", json={"genres": []})
    client = await hass_client()
    url = "/api/media_library/history"
    assert (await (await client.get("/api/media_library/config")).json())["history"] is True

    page = await (await client.get(url)).json()
    assert [(t["title"], t["id"], t["set"], t["providers"], t["flags"]["watched"]) for t in page["changes"]] == [("Dune", 1, {"watched": True}, ["netflix"], False)]
    assert [(r["show_title"], r["media_type"], r["reason"]) for r in page["review"]] == [("Show", "tv", "no_tmdb_id")]
    assert "private-profile" not in json.dumps(page) and TOKEN not in json.dumps(page)

    link = {"provider": "netflix", "media_type": "tv", "name": "Show", "tmdb_id": 2}
    for wrong in ({}, {**link, "tmdb_id": 0}, {**link, "media_type": "person"}, {**link, "name": ""}):
        assert (await client.post(f"{url}/link", json=wrong)).status == 400
    assert (await client.post(f"{url}/link", json={**link, "media_type": "movie", "tmdb_id": 404})).status == 502
    assert (await client.post(f"{url}/link", json=link)).status == 200
    page = await (await client.get(url)).json()
    assert (page["review"], page["links"]) == ([], [link])
    assert ("Dark", {"seasons": [2]}) in [(t["title"], t["set"]) for t in page["changes"]]
    assert ("Dark", 2, 1) in [(t["title"], t["season"], t["episode"]) for t in page["played"]]
    assert _library(hass, vod).get_items(hass_admin_user.id) == []

    movie, series = {"media_type": "movie", "tmdb_id": 1}, {"media_type": "tv", "tmdb_id": 2}
    for wrong in ({}, {"titles": []}, {"titles": [movie]}, {"titles": [{**movie, "take": "no"}]}):
        assert (await client.post(url, json=wrong)).status == 400
    # Only what was named is imported.
    page = await (await client.post(url, json={"titles": [{**series, "take": True}]})).json()
    assert (page["written"], [t["title"] for t in page["changes"]]) == (True, ["Dark"])
    assert _library(hass, vod).get_item(hass_admin_user.id, "movie", 1) is None
    # What was left out stays out, also for the action, until it is wanted after all.
    await client.post(url, json={"titles": [{**movie, "take": False}]})
    await _run(hass, "vod_tracker_sync", {}, hass_admin_user)
    page = await (await client.get(url)).json()
    assert (page["changes"], [t["title"] for t in page["skipped"]]) == ([], ["Dune"])
    assert _library(hass, vod).get_item(hass_admin_user.id, "movie", 1) is None
    await client.post(url, json={"titles": [{**movie, "take": True}]})
    assert _library(hass, vod).get_item(hass_admin_user.id, "movie", 1)["watched"] is True
    page = await (await client.get(url)).json()
    assert (page["changes"], page["skipped"], len(page["played"]), page["conflicts"]) == ([], [], 2, [])
    # Undoing the assignment keeps what was imported.
    await client.post(f"{url}/link", json={**link, "tmdb_id": None})
    page = await (await client.get(url)).json()
    assert (len(page["review"]), page["links"]) == (1, [])
    assert _library(hass, vod).get_item(hass_admin_user.id, "tv", 2)["seasons"] == [2]


async def test_the_page_is_closed_to_others(hass, hass_client, hass_read_only_access_token, vod):
    client = await hass_client(hass_read_only_access_token)
    for method, url in (("get", "history"), ("post", "history"), ("post", "history/link")):
        assert (await getattr(client, method)(f"/api/media_library/{url}")).status == 403


async def test_the_page_without_vod_tracker(hass, hass_client):
    await _setup(hass)
    assert (await (await hass_client()).get("/api/media_library/history")).status == 404
