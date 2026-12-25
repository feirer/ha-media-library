# HA Media Library

Private Home Assistant integration for discovering films and series through TMDB, tracking personal libraries and watchlists, and launching streaming apps on selected TVs.

## Scope

- One search across **movies and series**
- Austrian availability for Netflix, Prime Video and Disney+
- Details, cast, collections/trilogies, seasons and recommendations
- Per-user watchlist, watched state and ownership (`Blu-ray`, `digital purchase`, ...)
- Own sidebar page ("Film & Serien") for desktop, tablet and phone, using Fluvy's colours when the theme is active
- Starting a streaming app on an LG webOS TV, only through an explicit click

TMDB is used only for catalogue metadata and provider availability. Personal ownership and list state remain local to Home Assistant.

## Setup

1. Obtain a personal TMDB **v3 API key** from <https://www.themoviedb.org/settings/api>.
2. Install this repository as a HACS custom integration, or copy `custom_components/media_library` into your `custom_components` folder, then restart Home Assistant.
3. Add **Media Library** in *Settings → Devices & services* and enter the key there.
4. Open the integration's options to choose region, streaming services and TVs. The room names on the buttons come from the areas of the TVs.

The API key is stored by Home Assistant in its configuration entry, never in this repository.

## Tests

```bash
pip install -r requirements_test.txt
python -m pytest
node --test tests/*.mjs
```

## Plan

The concept and the remaining steps (small dashboard card, TV mode) are in [docs/KONZEPT.md](docs/KONZEPT.md) (German).
