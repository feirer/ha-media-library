# HA Media Library

Private Home Assistant integration for discovering films and series through TMDB, tracking personal libraries and watchlists, and launching streaming apps on selected TVs.

## Scope

- One search across **movies and series**
- Austrian availability for Netflix, Prime Video and Disney+
- Details, cast, collections/trilogies, seasons and recommendations
- Per-user watchlist, watched state and ownership (`Blu-ray`, `digital purchase`, ...)
- Later: a Fluvy-styled custom card and app-start buttons for living-room and bedroom TVs

TMDB is used only for catalogue metadata and provider availability. Personal ownership and list state remain local to Home Assistant.

## Setup (coming next)

1. Obtain a personal TMDB **v3 API key** from <https://www.themoviedb.org/settings/api>.
2. Install this repository as a HACS custom integration.
3. Add **Media Library** in *Settings → Devices & services* and enter the key there.

The API key is stored by Home Assistant in its configuration entry, never in this repository.

## Delivery plan

1. Backend: TMDB search/detail/provider client and local list storage
2. UI: Fluvy-styled search, detail and collection views
3. Playback: provider-app buttons for LG living room and bedroom TVs
