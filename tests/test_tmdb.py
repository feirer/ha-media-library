"""Tests for matching streaming services."""

from custom_components.media_library.tmdb import TmdbClient

from test_api import API


def _client(hass, *services):
    return TmdbClient(hass, api_key="test", region="AT", services=list(services))


async def test_free_services_count_but_shops_do_not(hass):
    client = _client(hass, "ORF ON", "Netflix", "WOW", "Rakuten TV")
    names = client.service_names({
        "free": [{"provider_name": "ORF ON"}],
        "flatrate": [{"provider_name": "Netflix Standard with Ads"}, {"provider_name": "WOW Presents Plus"}],
        "rent": [{"provider_name": "Rakuten TV"}],
    })
    assert names == ["ORF ON", "Netflix"]


async def test_provider_list_is_ranked_and_leaves_out_parts_and_shops(hass, aioclient_mock):
    names = [
        "Joyn", "Netflix", "HBO Max", "HBO Max Amazon Channel", "ARD Plus Amazon channel ", "Paramount Plus Apple TV channel", "Amazon Arthaus Channel",
        "Netflix Standard with Ads", "Sky Store", "Amazon Video",
    ]
    ranks = {"Joyn": 9, "Netflix": 0}
    results = [{"provider_id": i, "provider_name": n, "display_priorities": {"AT": ranks.get(n, 5)}} for i, n in enumerate(names)]
    aioclient_mock.get(f"{API}/watch/providers/movie", json={"results": results[:3]})
    aioclient_mock.get(f"{API}/watch/providers/tv", json={"results": results[1:]})
    assert await _client(hass).async_providers() == ["Netflix", "HBO Max", "Joyn"]
