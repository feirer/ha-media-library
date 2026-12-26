# HA Media Library

Home Assistant integration for discovering films and series through TMDB, tracking personal libraries and watchlists, and launching streaming apps on selected TVs.

## Scope

- One search across **movies and series**
- Austrian availability for Netflix, Prime Video and Disney+
- Details, cast, collections/trilogies, seasons and recommendations
- Per-user watchlist, watched state and ownership (`Blu-ray`, `digital purchase`, ...)
- Own sidebar page ("Film & Serien") for desktop, tablet and phone, using Fluvy's colours when the theme is active
- A small dashboard card with tonight's suggestion
- A daily notification when a title on your watchlist starts streaming on one of your services
- Starting a streaming app on an LG webOS TV, only through an explicit click

TMDB is used only for catalogue metadata and provider availability. Personal ownership and list state remain local to Home Assistant.

## Setup

1. Obtain a personal TMDB **v3 API key** from <https://www.themoviedb.org/settings/api>.
2. Install this repository as a HACS custom integration, or copy `custom_components/media_library` into your `custom_components` folder, then restart Home Assistant.
3. Add **Media Library** in *Settings → Devices & services* and enter the key there.
4. Open the integration's options to choose region, streaming services, TVs and notifications. The room names on the buttons come from the areas of the TVs.

The API key is stored by Home Assistant in its configuration entry, never in this repository.

## Dashboard card

The card shows tonight's suggestion, the same one as on the page, and starts it on the chosen TV with a click. It is available on every dashboard without adding a resource: choose **Film & Serien** in the card picker, or use

```yaml
type: custom:media-library-card
```

On *Fluvy · Home*, open **Customise** and add it under your own cards.

## Notifications

Once a day, between 17:00 and 18:00, the integration checks every unwatched title on the watchlists. If a title had none of your services at the last check and now has one, its owner gets a push message on every phone with the Home Assistant app signed in as that user. Without a phone it appears in Home Assistant's own notifications. The first check only takes stock.

For automations, the event `media_library_available` carries `user_id`, `media_type`, `tmdb_id`, `title`, `services` and `url`.

## Data and privacy

- Search terms and title numbers go from Home Assistant to TMDB, together with your API key.
- Your browser loads pictures directly from TMDB, and a trailer from YouTube only after you press *Trailer*.
- Watchlist, watched state and ownership stay in Home Assistant.

## Credits

<img src="custom_components/media_library/frontend/tmdb.svg" alt="TMDB" height="16">

This product uses TMDB and the TMDB APIs but is not endorsed, certified, or otherwise approved by TMDB. Film data and pictures come from [TMDB](https://www.themoviedb.org), streaming availability from [JustWatch](https://www.justwatch.com). TMDB's [API terms](https://www.themoviedb.org/api-terms-of-use) apply to everyone who uses their own key and allow non-commercial use only.

[Lit](https://lit.dev) is included under the [BSD 3-Clause License](custom_components/media_library/frontend/lit.LICENSE.txt). The TMDB logo belongs to TMDB. Netflix, Prime Video, Disney+, Fluvy and other names belong to their owners; this project is not affiliated with them.

## Tests

```bash
pip install -r requirements_test.txt
python -m pytest
node --test tests/*.mjs
```

## Plan

The concept and the remaining step (TV mode) are described in [docs/KONZEPT.md](docs/KONZEPT.md) (German).
