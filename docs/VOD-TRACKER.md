# VOD Tracker

WatchDB can read the playback history of your own VOD Tracker server and mark finished movies and seasons as watched. This is off by default, only imports when you start it, and never removes or replaces a mark you made.

## Setup

1. Open *Settings → Devices & services → WatchDB*, press the gear and choose **VOD Tracker**.
2. Turn it on and enter the address, such as `https://vod.example.com`, and the read-only token for WatchDB. Both are tried when you save.
3. Open *Library → History* in WatchDB, check what is new and import it. Or run `media_library.vod_tracker_preview` and then `media_library.vod_tracker_sync` under *Developer tools → Actions*.

The number of days to look back is 30 unless you change it, at most 365. The address must start with `https://`. (Version 0.11 used `configuration.yaml` instead; remove that block.)

*Library → History* is for administrators. It shows what was played, what would be marked, and what could not be assigned. *Assign* confirms once which TMDB title a series or movie means; after that it counts for all its episodes. Tap a poster to leave a title out before importing. *Hide* does the same for recently watched and started titles. A hidden title stays out of the history, the start page and the actions below until you bring it back under *Hidden*; marks it already has are kept. *Undo* forgets the assignment and keeps marks that were already imported.

The start page shows them started and recently watched titles as rows. Started titles without a TMDB number appear only in the history.

Both actions need administrator rights or an automation. Without `person` they work on the library of the user who runs them; an automation has to name one:

```yaml
action: media_library.vod_tracker_preview
data:
  person: person.name
response_variable: preview
```

## What the answer means

| Field | Content |
| --- | --- |
| `written` | `true` for the import, `false` for the preview |
| `changes` | Marks that are set, by title |
| `skipped` | Titles you hid on the page |
| `conflicts` | Marks that are left out because you removed them by hand |
| `review` | Finished titles that could not be assigned for certain, with the reason |
| `new_events` | Playbacks that were not imported before, with source and service |
| `played` | Every title with its last playback, newest first |
| `links` | Assignments you confirmed |
| `in_progress` | Started, not finished; for information only |
| `profiles` | How many profiles the history contains per service |
| `limit_reached` | The server sent 500 entries, so older ones are probably missing |

To settle an entry in `review`, assign it on the page, or look the title up in WatchDB and mark it there, or use `media_library.search` and `media_library.update_title`.

## Data flow

```text
GET /api/integrations/watchdb/history ─┐
                                       ├─ assign ─ compare with the library ─ answer
GET /api/integrations/watchdb/library ─┘                                    └ only sync: events, marks
```

- The history says what was played when. The library supplies the TMDB number for the same service and content.
- Without a TMDB number, with several different ones, or if the type does not fit, a title is listed under `review`. Titles are never compared by name, unless you confirmed what a name means.
- Only `completed: true` counts, which VOD Tracker sets from 85 %.
- A movie becomes watched. WatchDB knows seasons, not episodes: a season is ticked once all its episodes are imported and none is announced any more. When all seasons that are out are ticked, the series is watched. Specials are ignored.
- The date is that of the playback, not of the import.

Imported events are kept in `.storage/media_library.vod_tracker`, apart from the library: source, service, TMDB number, type, season, episode and end. The titles you hid and the assignments you confirmed are in the same file. Source to end together identify an event, so repeated runs add nothing twice. The session ids and `updatedAt` of VOD Tracker change and are not used.

## Marks made by hand

WatchDB remembers when a mark is removed, and an import does not set it again until you do. Versions before 0.11 did not remember this. A title without any mark left counts as removed by hand. If a title is still on the watchlist, owned or has other marks, an earlier removal cannot be recognised, so look at the first preview closely.

## Limits

- **All profiles count.** The import goes into one library, no matter which profile played a title. If `profiles` shows more than one, the history may contain what others watched.
- **500 entries.** VOD Tracker sends at most 500 entries per request and has no pages. With `limit_reached`, choose fewer days and run the import more often. The library has no time limit, so a title missing there ends up under `review`. The lasting solution would be pages or a feed of changes with stable ids in VOD Tracker.
- **The TMDB number is trusted.** If VOD Tracker assigned a wrong one, the preview shows it: `title` is the name at TMDB, `source_title` the one from the service.
- Seasons whose episodes TMDB does not number from 1 are not ticked.
- There is no automatic import. An automation can start `vod_tracker_sync`.

## Privacy

- The token goes only to the configured address, over HTTPS and never to a redirect. It does not appear in logs, error messages or answers, and the settings never show it again.
- Home Assistant keeps it unencrypted in its own configuration (`.storage/core.config_entries`), like the TMDB key, so it is also part of backups.
- Profile and content ids are not stored or shown.
- The history covers everyone who uses the tracked accounts, so only administrators may read it.
