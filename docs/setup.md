# Setup

## Contents

- [What you need](#what-you-need)
- [Install the Playback Reporting plugin](#install-the-playback-reporting-plugin)
- [Steps](#steps)
- [Webhooks](#webhooks)
- [Running without Docker](#running-without-docker)

## What you need

- Jellyfin (checked on 12.4) and an admin API key (Dashboard > API Keys).
- The Playback Reporting plugin in Jellyfin (below).
- A webhook URL: a Discord channel webhook, or anything that accepts JSON (Slack bridges, Apprise, your own code).

## Install the Playback Reporting plugin

1. In Jellyfin: Dashboard > Plugins > Catalog, find **Playback Reporting**, install it.
2. Restart Jellyfin. The plugin starts recording plays from then on; it knows nothing about earlier ones.
3. Optional, for the year post: in the plugin's settings page, keep the data for at least 24 months (its default is
   3 months).

## Steps

1. Copy `.env.example` to `.env` and fill in the Jellyfin URL, the key and the webhook URL.
2. Make the data folder writable by the container user: `mkdir data && sudo chown 999 data`.
3. Set `TZ` in `compose.example.yaml` to your time zone, so the post goes out at your morning, not UTC's.
4. `docker compose -f compose.example.yaml up -d`.
5. `docker compose -f compose.example.yaml exec lombo-wrapped lombo-wrapped doctor` and fix every `[FAIL]`.
6. `... exec lombo-wrapped lombo-wrapped plan` shows the post that would go out (`plan --month 2026-11` for another
   month). Nothing is sent.
7. Set `LOMBO_WRAPPED_DRY_RUN=false` and restart. The next post goes out on the 1st of the month (or right away if
   last month's post is still due).

## Webhooks

- `LOMBO_WRAPPED_WEBHOOK_FORMAT=discord` (default): one message with an embed per period. Make the webhook in Discord:
  channel settings, Integrations, Webhooks.
- `LOMBO_WRAPPED_WEBHOOK_FORMAT=generic`: JSON with the numbers and a `text` field. The shape is in
  [contracts.md](contracts.md).

## Running without Docker

```sh
pip install .
export LOMBO_WRAPPED_JELLYFIN_URL=http://localhost:8096 ...   # see .env.example
export LOMBO_WRAPPED_STATE_FILE=$HOME/.lombo-wrapped.json
lombo-wrapped doctor
lombo-wrapped run --loop
```

A daily cron job with `lombo-wrapped run` works as well as `--loop`.
