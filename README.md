# HA Media Library

Home Assistant integration for discovering films and series through TMDB, tracking personal libraries and watchlists, and launching streaming apps on selected TVs.

## Scope

- One search across **movies and series**
- Availability on the streaming services you choose, from all services TMDB knows in your country, including free ones
- In German or English
- Details, cast, collections/trilogies, seasons and recommendations
- Per-user watchlist, watched state and ownership (`Blu-ray`, `digital purchase`, ...)
- Own sidebar page ("Film & Serien" or "Movies & Series") for desktop, tablet and phone, using Fluvy's colours when the theme is active
- A small dashboard card with tonight's suggestion
- A daily notification when a title on your watchlist starts streaming on one of your services
- Starting a streaming app on an LG webOS TV or an Android TV / Google TV device, only through an explicit click
- TV mode for a remote control

TMDB is used only for catalogue metadata and provider availability. Personal ownership and list state remain local to Home Assistant.

## Setup

1. Obtain a personal TMDB **v3 API key** from <https://www.themoviedb.org/settings/api>.
2. Install this repository as a HACS custom integration, or copy `custom_components/media_library` into your `custom_components` folder, then restart Home Assistant.
3. Add **Media Library** in *Settings → Devices & services* and enter the key, your country and the language there. The key is checked right away; to replace it later, choose *Reconfigure* in the entry's menu.
4. Open the integration's options and go through the four groups below.

| Group | Settings |
| --- | --- |
| Country and language | The country decides which services exist and what they offer. The language is for titles and descriptions; the page itself follows each user's Home Assistant profile: German, or English for everyone else. |
| Streaming services | Your services, in the order of the buttons. Shops that only rent or sell are not listed. |
| TVs and TV mode | Which TVs to use and which one is preselected, the TV mode, and how each service opens. Rooms come from the areas of the TVs. |
| Notifications | On or off, and the time of the daily check. |

To open a service, an LG TV needs the name of its app and an Android TV needs a link. Netflix, Prime Video and Disney+ are filled in. For other services choose the app from the list the LG TV reports while it is on, or enter the link. Without one the service is shown, but without a button.

The API key is stored by Home Assistant in its configuration entry, never in this repository.

## Dashboard card

The card shows tonight's suggestion, the same one as on the page, and starts it on the chosen TV with a click. It is available on every dashboard without adding a resource: choose **Film & Serien** in the card picker, or use

```yaml
type: custom:media-library-card
```

On *Fluvy · Home*, open **Customise** and add it under your own cards.

## TV mode

`/film-serien/screen` shows the same page for a TV: large, without the sidebar, and operated with the arrow keys, OK and Back of a remote. It has not been tested on a real Google TV device yet.

1. Set up *Android TV Remote* in Home Assistant for the device. It is used to open the apps and trailers.
2. Create a separate Home Assistant user for the TV, without administrator rights.
3. In the integration's options choose this user for the TV mode, and whose library it shows. This user then always gets the TV mode.
4. Sign in as this user in the Home Assistant app on the TV and open **Film & Serien** once. From then on it is the first page this user sees, unless another default dashboard was chosen in the profile.

## Notifications

Once a day, at 17:00 unless you choose another time, the integration checks every unwatched title on the watchlists. If a title had none of your services at the last check and now has one, its owner gets a push message on every phone with the Home Assistant app signed in as that user. Without a phone it appears in Home Assistant's own notifications. The first check only takes stock.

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

The concept is described in [docs/KONZEPT.md](docs/KONZEPT.md) (German).
