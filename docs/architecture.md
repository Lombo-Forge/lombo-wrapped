# How it is built

## Contents

- [The shape](#the-shape)
- [Where the numbers come from](#where-the-numbers-come-from)
- [core.py: what it takes and returns](#corepy-what-it-takes-and-returns)
- [The summary document and webhook bodies](#the-summary-document-and-webhook-bodies)
- [Settings](#settings)
- [What each command prints](#what-each-command-prints)
- [Safe by default](#safe-by-default)

## The shape

```
Jellyfin + Playback Reporting  <--  jellyfin.py  -->  cli.py  -->  core.py (pure: periods, sums, messages)
                                                        |  \
                                         state.py  <----+   +-->  notify.py  -->  your webhook
```

`cli.py` reads the clock, the state file and Jellyfin, hands plain data to `core.py`, and posts what it
gets back. `core.py` never touches the network, the disk or the clock, so its tests need no server.

## Where the numbers come from

Jellyfin's **Playback Reporting** plugin (from Jellyfin's own plugin catalogue) writes one row per play into
its `PlaybackActivity` table. LomboWrapped reads it through the plugin's
`POST /user_usage_stats/submit_custom_query` endpoint, with a body of
`{"CustomQueryString": "<SQL>", "ReplaceUserId": false}`. The answer (checked against plugin 19.0.0.0 on
Jellyfin 12.4) is always HTTP 200:

```json
{"colums": ["UserId", "ItemType", "ItemName", "Day", "Seconds"],
 "results": [["9f98...", "Episode", "Example Show - s01e02 - Second", "2026-11-10", "3600"]],
 "message": ""}
```

- The key really is spelled `colums`, and every value is a string.
- A failed query is also HTTP 200: `colums` and `results` are empty and `message` starts with `Error`.
  `jellyfin.py` turns that into a `JellyfinError`.
- Episodes are stored as `Series - sNNeNN - Episode name`; movies by their name. `core.title_key()` folds an
  episode into its show, so a show counts as one title.
- `DateCreated` is text such as `2026-12-04 23:30:44.0973940`, so a month is a plain text range.
- The endpoint needs an admin key (a user's token gets 403) and runs **any** SQL, writes included. LomboWrapped only
  sends three fixed `SELECT` statements; the only values in them are dates it formats itself.
- Without the plugin the endpoint answers 404; `doctor` says the plugin is missing.
- The plugin keeps 3 months by default (`MaxDataAge` in `GET /System/Configuration/playback_reporting`; -1 is
  forever). A year post needs the whole year and the year before for its comparison, so `doctor` warns below 24.

User names come from `GET /Users`. A play by a user that no longer exists is shown as "Someone".

## core.py: what it takes and returns

| Function | Takes | Returns |
|---|---|---|
| `title_key(item_type, item_name)` | the row's `ItemType` and `ItemName` | the show name for an episode, else the name |
| `month_start(d, back=0)` | a date | the first day of the month `back` months before `d`'s month |
| `parse_month(text)` | `YYYY-MM` | the first day of that month; `ValueError` otherwise |
| `trend_pct(cur, prev)` | seconds this period and the one before | whole percent change, or `None` when the period before had under an hour |
| `periods(month)` | first day of the month to sum up | `[Period]`: that month, plus the whole year when it is December |
| `due(now, post_hour, until_day, last_posted)` | local time, settings, the last posted month (`YYYY-MM` or `None`) | `(True, month)` or `(False, why)` |
| `summarize(period, plays, prev_seconds, names, data_since, show_viewers, top=3)` | a `Period`, `[Play]` in it, total seconds of the period before, user id to name, the oldest recorded play | the summary document ([contracts.md](contracts.md)) |
| `text(summary, server)` | a summary | plain text, several lines |
| `discord_body(summaries, server)` / `generic_body(summaries, server)` | the summaries of one post | the JSON body to post |

`Play` is `(user_id, item_type, item_name, day, seconds)`. `Period` is `(key, label, start, end, prev_start,
prev_end)`, with `end` and `prev_end` exclusive.

## The summary document and webhook bodies

They are promises to other programs, so they live in [contracts.md](contracts.md).

## Settings

Every setting is an environment variable with the `LOMBO_WRAPPED_` prefix, validated in `config.py`. A bad value
stops the app at start-up with a message that names it.

| Setting | Default | What it does |
|---|---|---|
| `JELLYFIN_URL` | (required) | Jellyfin as this app sees it. |
| `JELLYFIN_API_KEY` | (required) | An admin API key (Dashboard > API Keys). |
| `WEBHOOK_URL` | empty | Where to post. Empty means nothing is posted. |
| `WEBHOOK_FORMAT` | `discord` | `discord` (an embed) or `generic` (JSON with the numbers and a `text` field). |
| `SHOW_VIEWERS` | `true` | `false` leaves the top viewers' names out. |
| `POST_HOUR` | `10` | Hour of the day (0 to 23, the container's time zone) from which the post goes out. |
| `POST_UNTIL_DAY` | `7` | Last day of the month a missed post is still sent (1 to 28). After it, that month is skipped. |
| `STATE_FILE` | `/data/state.json` | Remembers the last posted month. |
| `DRY_RUN` | `true` | `true` posts nothing and records nothing. |
| `INTERVAL_SECONDS` | `3600` | Seconds between rounds with `run --loop` (at least 60). |

## What each command prints

- `doctor`: one `[ ok ]`, `[WARN]` or `[FAIL]` line each for: Jellyfin reachable, API key accepted, Playback
  Reporting plugin installed and active, plays readable (how many, since when), how long the plugin keeps data,
  users readable, the webhook and its format, the state file, and the mode. Exit 1 on any `[FAIL]`.
- `plan [--month YYYY-MM]`: the post as text for last month (or the given month; December adds the year), then
  one line `Due now: yes` or `Due now: no (<why>)` (only without `--month`). Never posts or writes.
- `run [--loop]`: when a post is due, `posted <labels>` (for example `posted December 2026, 2026`); in dry run,
  or with no webhook, the text and `dry run: nothing posted` or `no webhook set: nothing posted`; when it is not
  due, `not due: <why>`. Errors are `[FAIL] ...` on standard error;
  in `--loop` the next round still runs.

## Safe by default

- `DRY_RUN` is true until the person sets it to false; a dry run never writes the state file.
- `plan` never posts and never writes.
- A failed query, a bad row or a failed post means nothing is recorded, so the next round tries again. A period is
  marked posted only after every message of it was accepted.
- Only `SELECT` statements are sent to the custom query endpoint.
