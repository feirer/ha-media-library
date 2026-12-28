"""Tests for the optional prices."""

import pytest

from test_api import _custom_integrations, _setup  # noqa: F401

PRICES = "https://api.movieofthenight.com/v4"
KEY = "secret-key"


def _offer(kind, amount, service="Shop"):
    price = {"price": {"amount": amount, "currency": "EUR"}} if amount else {}
    return {"type": kind, "service": {"name": service}, **price}


async def test_lowest_prices_are_asked_for_once(hass, hass_client, aioclient_mock):
    await _setup(hass, options={"prices_enabled": True, "prices_key": KEY})
    aioclient_mock.get(f"{PRICES}/shows/tv/2", json={
        "streamingOptions": {"at": [_offer("buy", None), _offer("subscription", None)]},
        "seasons": [
            {"title": "Season 1", "streamingOptions": {"at": [
                _offer("buy", "14.99"), _offer("buy", "9.99", "Store"), _offer("rent", "10.00"), _offer("addon", "1.00"),
            ], "de": [_offer("buy", "1.00")]}},
            {"title": "season_10.0", "streamingOptions": {}}, {"title": "Specials", "streamingOptions": {"at": [_offer("buy", "1.00")]}},
        ],
    })
    aioclient_mock.get(f"{PRICES}/shows/movie/404", status=404)
    aioclient_mock.get(f"{PRICES}/shows/movie/3", status=429, text=KEY)
    client = await hass_client()
    for _ in range(2):
        assert await (await client.get("/api/media_library/prices/tv/2")).json() == {"title": {}, "seasons": {
            "1": {"buy": {"amount": 9.99, "currency": "EUR", "service": "Store"}, "rent": {"amount": 10.0, "currency": "EUR", "service": "Shop"}},
            "10": {},
        }}
    calls = [call for call in aioclient_mock.mock_calls if str(call[1]).startswith(PRICES)]
    assert [(dict(url.query), headers) for _, url, _, headers in calls] == [
        ({"country": "at", "series_granularity": "season"}, {"X-API-Key": KEY})
    ]
    assert await (await client.get("/api/media_library/prices/movie/404")).json() == {"title": {}, "seasons": {}}
    failed = await client.get("/api/media_library/prices/movie/3")
    assert failed.status == 502 and KEY not in await failed.text()


async def test_prices_are_off_without_a_key(hass, hass_client, aioclient_mock):
    await _setup(hass)
    assert (await (await hass_client()).get("/api/media_library/prices/movie/1")).status == 404
    assert not aioclient_mock.mock_calls


@pytest.mark.parametrize(("status", "error"), [
    (401, {"prices_key": "prices_invalid_auth"}), (404, {"base": "prices_country"}), (429, {"base": "prices_cannot_connect"}),
])
async def test_the_key_is_checked_and_never_shown(hass, aioclient_mock, status, error):
    entry = await _setup(hass)

    async def save(**values):
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        flow = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "prices"})
        assert KEY not in str(flow["data_schema"].schema)
        result = await hass.config_entries.options.async_configure(flow["flow_id"], {"prices_enabled": True, **values})
        await hass.async_block_till_done()
        return result

    assert (await save())["errors"] == {"prices_key": "key_required"}
    aioclient_mock.get(f"{PRICES}/countries/at", status=status)
    assert (await save(prices_key=KEY))["errors"] == error
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{PRICES}/countries/at", json={"countryCode": "at"})
    before = dict(entry.options)
    assert (await save(prices_key=f" {KEY} "))["type"] == "create_entry"
    assert entry.options == {**before, "prices_enabled": True, "prices_key": KEY}
    await save(prices_enabled=False)
    assert entry.options == {**before, "prices_enabled": False, "prices_key": KEY}


async def test_links_open_included_titles_only(hass, hass_client, aioclient_mock):
    await _setup(hass, options={"prices_enabled": True, "prices_key": KEY})
    prime = "https://app.primevideo.com/detail?gti=amzn1.dv.gti.0a1b2c3d-0000-1111-2222-333344445555"

    def option(kind, service, link):
        return {"type": kind, "service": {"id": service, "name": service}, "link": link}

    aioclient_mock.get(f"{PRICES}/shows/movie/1", json={"streamingOptions": {"de": [option("subscription", "disney", "https://www.disneyplus.com/browse/entity-1")], "at": [
        option("rent", "prime", prime + "-rent"), option("addon", "prime", prime + "-addon"),
        option("subscription", "netflix", "https://www.netflix.com/title/123"), option("subscription", "prime", prime),
        option("subscription", "apple", "https://tv.apple.com/at/movie/x"),
    ]}})
    aioclient_mock.get(f"{PRICES}/shows/movie/2", json={"streamingOptions": {"at": [
        option("subscription", "netflix", "https://evil.example.com/title/123"), option("subscription", "prime", None),
    ]}})
    aioclient_mock.get(f"{PRICES}/shows/movie/3", status=429, text=KEY)
    client = await hass_client()
    links = await (await client.get("/api/media_library/links/movie/1")).json()
    assert links == {"Netflix": "https://www.netflix.com/title/123?source=30", "Amazon Prime Video": prime}
    # Prices come with the same answer, so they cost no further request.
    calls = aioclient_mock.call_count
    assert (await client.get("/api/media_library/prices/movie/1")).status == 200
    assert aioclient_mock.call_count == calls
    assert await (await client.get("/api/media_library/links/movie/2")).json() == {}
    failed = await client.get("/api/media_library/links/movie/3")
    assert failed.status == 502 and KEY not in await failed.text()


async def test_links_are_off_without_a_key(hass, hass_client, aioclient_mock):
    await _setup(hass)
    assert (await (await hass_client()).get("/api/media_library/links/movie/1")).status == 404
    assert not aioclient_mock.mock_calls
