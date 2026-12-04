# Security notes

## Contents

- [What it can reach](#what-it-can-reach)
- [The query endpoint](#the-query-endpoint)
- [What it posts](#what-it-posts)
- [The files it writes](#the-files-it-writes)

This is the author's own review. There has been no independent one.

## What it can reach

It needs an admin API key: the Playback Reporting query endpoint refuses anyone else (HTTP 403). An admin key can
change anything in Jellyfin, so give LomboWrapped its own key and revoke it alone if needed. It uses the key only
for `GET /System/Info`, `GET /Plugins`, `GET /Users`, `GET /System/Configuration/playback_reporting` and the query
endpoint below. It has no server of its own and listens on no port.

## The query endpoint

`POST /user_usage_stats/submit_custom_query` runs any SQL it is sent on the plugin's database, writes included.
LomboWrapped sends only three fixed `SELECT` statements; the only values in them are dates it formats itself from
the clock or from `--month YYYY-MM` (checked as a date first). `jellyfin.py` refuses to send anything that does not
start with `SELECT`.

## What it posts

Server name, hours, a weekday, titles, and (unless `SHOW_VIEWERS=false`) the top three user names with their hours.
Think about who can read the channel before posting viewers' names. Nothing else leaves the machine.

## The files it writes

Only the state file (`{"last_posted": "2026-11"}`), replaced atomically. It holds no key.
