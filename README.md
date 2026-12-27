<img src="https://raw.githubusercontent.com/feirer/ha-media-library/main/custom_components/media_library/brand/logo%402x.png" alt="Popcorn logo" width="128">

# WatchDB for Home Assistant

Home Assistant integration for discovering films and series through TMDB, tracking personal libraries and watchlists, and launching streaming apps on selected TVs.

## Scope

- One search across **movies and series**
- Availability on the streaming services you choose, from all services TMDB knows in your country, including free ones
- In German or English
- Details, cast, collections/trilogies, seasons and recommendations
- Per-user watchlist, watched state and ownership (`Blu-ray`, `digital purchase`, ...)
- Your own rating for what you watched, from thumbs down to two thumbs up
- Own sidebar page ("WatchDB") for desktop, tablet and phone, using Fluvy's colours when the theme is active
- A small dashboard card with tonight's suggestion
- A daily notification when a title on your watchlist starts streaming on one of your services, or a series you watched gets a new season
- Starting a streaming app on an LG webOS TV or an Android TV / Google TV device, only through an explicit click
- A *Movie night* button that also starts a scene or script, such as dimming the lights
- TV mode for a remote control
- Actions for automations and AI assistants: search, save titles, leave tips on the start page

TMDB is used only for catalogue metadata and provider availability. Personal ownership and list state remain local to Home Assistant.

## Setup

1. Obtain a personal TMDB **v3 API key** from <https://www.themoviedb.org/settings/api>.
2. Install this repository as a HACS custom integration, or copy `custom_components/media_library` into your `custom_components` folder, then restart Home Assistant. After an update, the page and *Settings → System → Repairs* tell administrators that a restart is needed and offer it.
3. Add **WatchDB** in *Settings → Devices & services* and enter the key, your country and the language there. The key is checked right away; to replace it later, choose *Reconfigure* in the entry's menu.
4. Open the integration's options and go through the four groups below.

| Group | Settings |
| --- | --- |
| Country and language | The country decides which services exist and what they offer. The language is for titles and descriptions; the page itself follows each user's Home Assistant profile: German, or English for everyone else. |
| Streaming services | Your services, in the order of the buttons. Shops that only rent or sell are not listed. |
| TVs and TV mode | Which TVs to use and which one is preselected, the TV mode, the scene or script for movie night, and how each service opens. Rooms come from the areas of the TVs. |
| Notifications | Saved titles and new seasons, each on or off, and the time of the daily check. |

To open a service, an LG TV needs the name of its app and an Android TV needs a link. Netflix, Prime Video and Disney+ are filled in. For other services choose the app from the list the LG TV reports while it is on, or enter the link. Without one the service is shown, but without a button.

The API key is stored by Home Assistant in its configuration entry, never in this repository.

## Dashboard card

The card shows tonight's suggestion, the same one as on the page, and starts it on the chosen TV with a click. It is available on every dashboard without adding a resource: choose **WatchDB** in the card picker, or use

```yaml
type: custom:media-library-card
```

On *Fluvy · Home*, open **Customise** and add it under your own cards.

## TV mode

`/film-serien/screen` shows the same page for a TV: large, without the sidebar, and operated with the arrow keys, OK and Back of a remote. It has not been tested on a real Google TV device yet.

1. Set up *Android TV Remote* in Home Assistant for the device. It is used to open the apps and trailers.
2. Create a separate Home Assistant user for the TV, without administrator rights.
3. In the integration's options choose this user for the TV mode, and whose library it shows. This user then always gets the TV mode.
4. Sign in as this user in the Home Assistant app on the TV and open **WatchDB** once. From then on it is the first page this user sees, unless another default dashboard was chosen in the profile.

## Notifications

Once a day, at 17:00 unless you choose another time, the integration checks every unwatched title on the watchlists. If a title had none of your services at the last check and now has one, its owner gets a push message on every phone with the Home Assistant app signed in as that user. Without a phone it appears in Home Assistant's own notifications. The first check only takes stock.

The same check looks at every series you have watched, fully or in part, and tells you when a new season is out. It goes by TMDB's release date, so the season can reach your service later.

For automations, the event `media_library_available` carries `user_id`, `media_type`, `tmdb_id`, `title`, `services` and `url`.

## Actions for assistants

An assistant with access to Home Assistant, or an automation, can work with a library. These are normal Home Assistant actions, so they use its login and need no extra token:

| Action | Purpose |
| --- | --- |
| `media_library.search` | Finds titles by name (`query`) and returns their TMDB numbers, your services and what is saved about them. `rating` is TMDB's, `user_rating` your own: `down`, `neutral`, `up` or `double_up`. |
| `media_library.get_titles` | Returns a `list`: `watchlist`, `watched`, `owned` or `tips`. |
| `media_library.update_title` | Sets `watchlist` or `watched`, adds or removes seasons (`seasons_add`, `seasons_remove`) and ownership (`ownership_add`, `ownership_remove`), or leaves a `tip`. |
| `media_library.add_recommendation`, `remove_recommendation` | Leaves a tip with a `reason` and who it is `from`, or takes it away. |
| `media_library.add_reminder` | Reminds of a title at `remind_at`, with an optional `note`. |
| `media_library.list_reminders`, `complete_reminder`, `remove_reminder` | Lists reminders with their ids, marks one as done or deletes it by `reminder_id`. |
| `media_library.amazon_purchases_preview`, `amazon_purchases_import` | See [Amazon purchases](#amazon-purchases-one-time-import). |

Titles are named by `media_type` (`movie` or `tv`) and `tmdb_id` from the search. Only what is given changes, and running an action twice changes nothing more; `changed` in the answer lists what did. Without `person` the library of the user who runs the action is used. With `person: person.name` it is that person's; only administrators and automations may do that. None of these actions starts anything on a TV.

```yaml
action: media_library.update_title
data:
  media_type: movie
  tmdb_id: 438631
  ownership_add: Amazon Prime Video – digital gekauft
  person: person.patrick
```

Ownership is `blu_ray`, `amazon_digital` or `other`, or the label the answers show. Seasons have to be released; when all are ticked, the series counts as watched.

```yaml
action: media_library.add_recommendation
data:
  media_type: movie
  tmdb_id: 438631
  reason: Great pictures, and you liked Blade Runner.
  from: Jasper
  person: person.patrick
```

Recommendations appear in a row of their own on the start page until the title is saved, watched or dismissed. They never put a title on the watchlist and notify nobody.

```yaml
action: media_library.add_reminder
data:
  media_type: movie
  tmdb_id: 438631
  remind_at: "2027-01-03T19:00:00+01:00"
  note: Watch it together
  person: person.patrick
```

At that time a notification appears in Home Assistant and on the person's phones with the app, and the event `media_library_reminder` carries `user_id`, `media_type`, `tmdb_id`, `title` and `note`. Reminders survive a restart; one that was missed follows after the start. Notifications in Home Assistant itself are visible to all its users.

### Amazon purchases (one-time import)

Amazon has no interface for bought movies and series. WatchDB can read the list from the data Amazon sends on request in its privacy settings: `Purchases and Rentals.csv` in the Prime Video folder. This is a manual one-time import, nothing is ever fetched from Amazon.

1. Under *Developer tools → Actions* choose `media_library.amazon_purchases_preview`, upload the file and run it. An assistant sends the file to `/api/file_upload` of Home Assistant and passes the `file_id` as `file`.
2. Read the answer. `importable` titles are certain. `ambiguous` ones come with candidates and are never imported; add them with `update_title` and `ownership_add`.
3. Run `media_library.amazon_purchases_import` with `confirm: true`. It imports exactly what the last preview showed; a restart or changed settings discard the preview.

Rentals, refunds and deleted purchases are left out, and a season listed with all its episodes counts once. A title is certain if exactly one at TMDB has that name and was out when you bought it. Ownership is kept per title: a series counts as owned with a single season, the preview names the seasons. Home Assistant deletes the file as soon as it is read. Order numbers are neither stored nor returned.

## VOD Tracker (optional)

If you run your own VOD Tracker server, WatchDB can import finished movies and seasons from its playback history. It is off by default, shows a preview first and keeps every mark you made. The start page then also shows what you started and watched last. Setup, rules and limits are described in [docs/VOD-TRACKER.md](docs/VOD-TRACKER.md).

## Data and privacy

- Search terms and title numbers go from Home Assistant to TMDB, together with your API key.
- Your browser loads pictures directly from TMDB, and a trailer from YouTube only after you press *Trailer*.
- Watchlist, watched state and ownership stay in Home Assistant.
- With VOD Tracker enabled, Home Assistant reads the history from your server when an administrator opens the start page or the history, or when you run one of its actions, and sends nothing but the token.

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
