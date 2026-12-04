# Troubleshooting

## Contents

- [Start with doctor](#start-with-doctor)
- [Doctor lines](#doctor-lines)
- [Nothing is posted](#nothing-is-posted)
- [The numbers look wrong](#the-numbers-look-wrong)

## Start with doctor

`lombo-wrapped doctor` prints one line per check. Remove hostnames, addresses and keys before sharing the output.

## Doctor lines

| Line | Meaning and fix |
|---|---|
| `[FAIL] settings: LOMBO_WRAPPED_...` | A setting is missing or invalid; the message names it. |
| `Jellyfin reachable` fails | Wrong URL, or Jellyfin is down. From the container, `http://jellyfin:8096` needs a shared network. |
| `API key accepted: HTTP 401` | Wrong key. Create one in Dashboard > API Keys. |
| `Playback Reporting plugin: ... not installed` | Install it from Dashboard > Plugins > Catalog and restart Jellyfin. Without it there is nothing to sum up. |
| `Playback Reporting plugin: installed but ...` | The plugin did not load. Restart Jellyfin; if it stays, reinstall the plugin (it may not support your Jellyfin version). |
| `plays: HTTP 403` | The key is not an admin key. API keys from Dashboard > API Keys are. |
| `plays: 0 recorded` | The plugin is new: watch something for a minute (it ignores the first 20 seconds of a play). |
| `[WARN] plugin keeps: 3 months` | Fine for monthly posts. Raise it in the plugin's settings for a full year post. |
| `state file: cannot write` | Mount a writable folder at `/data` (`sudo chown 999 data`) or change `LOMBO_WRAPPED_STATE_FILE`. |

## Nothing is posted

- `run` prints `not due: ...` with the reason: before `POST_HOUR`, past `POST_UNTIL_DAY`, or already posted.
- `dry run: nothing posted`: set `LOMBO_WRAPPED_DRY_RUN=false`.
- `no webhook set`: set `LOMBO_WRAPPED_WEBHOOK_URL`.
- `[FAIL] webhook failed: HTTP 400`: the webhook refused the body. A Discord webhook needs `WEBHOOK_FORMAT=discord`.
  The month is not recorded, so the next round tries again.
- To post last month again, delete the state file (only within the posting window).

## The numbers look wrong

- Run `plan --month YYYY-MM` for the month and compare with the plugin's own reports in Jellyfin's dashboard.
- **No change shown**: the month before had under an hour, or the plugin's records start inside it.
- **A show appears once per episode**: the plugin stores an episode as `Show - s01e02 - Name`; a name in another
  shape is kept whole. Please open an issue with the `ItemName` (no personal details).
- **Hours are lower than expected**: the plugin only records a play after about 20 seconds, and plays from before it
  was installed are unknown.
- **Times are off by a few hours**: the month is cut on the dates the plugin stores, not your time zone.
