<p align="center"><img src="assets/banner.svg" alt="LomboWrapped" width="100%"></p>

<p align="center">
  <a href="LICENSE"><img alt="License: GPL-3.0" src="https://img.shields.io/github/license/Lombo-Forge/lombo-wrapped"></a>
  <a href="https://github.com/Lombo-Forge/lombo-wrapped/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/Lombo-Forge/lombo-wrapped/ci.yml?branch=main&label=CI"></a>
  <a href="https://github.com/Lombo-Forge/lombo-wrapped/actions/workflows/codeql.yml"><img alt="CodeQL" src="https://img.shields.io/github/actions/workflow/status/Lombo-Forge/lombo-wrapped/codeql.yml?branch=main&label=CodeQL"></a>
  <a href="https://github.com/Lombo-Forge/lombo-wrapped/releases"><img alt="Release" src="https://img.shields.io/github/v/release/Lombo-Forge/lombo-wrapped?include_prereleases"></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-blue">
  <a href="https://ko-fi.com/datlombardo"><img alt="Support on Ko-fi" src="https://img.shields.io/badge/Ko--fi-support-FF5E5B?logo=ko-fi&logoColor=white"></a>
</p>

# LomboWrapped

On the first days of each month, posts last month's viewing summary for your whole Jellyfin server to Discord or any
webhook: hours watched against the month before, how many people watched, the busiest weekday, the top titles and the
top viewers. After December it sums up the whole year too.

```text
$ lombo-wrapped plan
November 2026 on Example
Watched: 42 h (up 12%)
People: 5
Busiest day: Saturday
Most watched:
  1. Example Show · 11.5 h (3 people)
  2. Example Movie · 4.2 h (2 people)
  3. Another Show · 3.0 h (1 person)
Top viewers: Sam 15 h · Alex 9 h · Priya 7 h

Due now: no (posts from 10:00)
```

## Contents

- [Install in a minute](#install-in-a-minute)
- [Commands](#commands)
- [Settings](#settings)
- [What stays the same in 1.x](#what-stays-the-same-in-1x)
- [What is not verified](#what-is-not-verified)
- [FAQ](#faq)
- [Go further](#go-further)
- [Contributing and licence](#contributing-and-licence)

## Install in a minute

1. In Jellyfin, install the **Playback Reporting** plugin (Dashboard > Plugins > Catalog) and restart Jellyfin. It
   records plays from then on.
2. Create an API key (Dashboard > API Keys) and a webhook (for Discord: channel settings, Integrations, Webhooks).
3. Copy `.env.example` to `.env` and fill in the URL, the key and the webhook.
4. Start it:
   ```sh
   mkdir data && sudo chown 999 data
   docker compose -f compose.example.yaml up -d
   docker compose -f compose.example.yaml exec lombo-wrapped lombo-wrapped doctor
   ```

It starts in dry-run mode and posts nothing. Run `lombo-wrapped plan` to see the post, then set
`LOMBO_WRAPPED_DRY_RUN=false`. More in [docs/setup.md](docs/setup.md).

## Commands

| Command | What it does |
|---|---|
| `lombo-wrapped doctor` | Checks your settings, Jellyfin, the key, the Playback Reporting plugin and the state file. Exit code 1 if anything fails. |
| `lombo-wrapped plan` | Prints the post that would go out for last month, and whether it is due now. Never posts or writes anything. |
| `lombo-wrapped plan --month YYYY-MM` | The same for any month (December adds the whole year). |
| `lombo-wrapped run [--loop]` | Posts last month's summary when it is due (only when `DRY_RUN=false`), once per month. `--loop` checks every `LOMBO_WRAPPED_INTERVAL_SECONDS`. |

How it decides what and when to post: [docs/how-it-works.md](docs/how-it-works.md).

## Settings

Everything is an environment variable, listed with defaults in [.env.example](.env.example).

| Setting | Default | What it does |
|---|---|---|
| `LOMBO_WRAPPED_JELLYFIN_URL` | (required) | Jellyfin as this app sees it. |
| `LOMBO_WRAPPED_JELLYFIN_API_KEY` | (required) | An admin API key. |
| `LOMBO_WRAPPED_WEBHOOK_URL` | empty | Where to post. Empty means nothing is posted. |
| `LOMBO_WRAPPED_WEBHOOK_FORMAT` | `discord` | `discord` (an embed) or `generic` (JSON with the numbers and a `text` field, see [docs/contracts.md](docs/contracts.md)). |
| `LOMBO_WRAPPED_SHOW_VIEWERS` | `true` | `false` leaves the top viewers' names out. |
| `LOMBO_WRAPPED_POST_HOUR` | `10` | Hour of the day the post goes out, in the container's time zone (`TZ`). |
| `LOMBO_WRAPPED_POST_UNTIL_DAY` | `7` | A missed post is still sent up to this day of the month, then skipped. |
| `LOMBO_WRAPPED_STATE_FILE` | `/data/state.json` | Remembers the last month posted. |
| `LOMBO_WRAPPED_DRY_RUN` | `true` | `true` posts nothing. |
| `LOMBO_WRAPPED_INTERVAL_SECONDS` | `3600` | Time between checks with `run --loop`. |

## What stays the same in 1.x

The command names and their options, the `LOMBO_WRAPPED_*` setting names and what they mean, the state file and the summary document in [docs/contracts.md](docs/contracts.md) will not change in 1.x. New commands, settings and fields can be added, and a new setting has a default that
keeps the old behaviour. Something that has to go is named in the release notes of the release before it is removed.
It only reads Playback Reporting with SELECT queries and never posts a period twice.

## What is not verified

- **It was checked against one throwaway Jellyfin 12.4 with Playback Reporting 19.0.0.0** (the query answer, how
  episodes are named, a missing plugin, a post to a test receiver). Other versions may differ; `doctor` will tell you
  if the plugin's answer has changed shape.
- **It has not posted to a real Discord channel yet.** The embed follows Discord's documented limits but was only
  sent to a local test receiver.
- **Time zones:** months are cut on the dates the plugin stores. Whether those are the server's local time or UTC was
  not checked; near midnight on the last day of a month a play may land in the wrong month.
- **The year post** needs the plugin to keep data for 24 months (its default is 3); this was tested with made-up
  rows, not a real year.

## FAQ

**Is it safe to try?** Yes. Dry run is the default, and `plan` never posts or writes anything.

**Why the Playback Reporting plugin?** It already records every play on the server, so this app keeps no history of
its own and needs no database.

**Will it post twice after a restart?** No. The last month posted is kept in the state file (mount `/data`).

**Can I leave names out?** Set `LOMBO_WRAPPED_SHOW_VIEWERS=false`.

**How do I make the post look like my server?** Three things, none of them code:

- **The name in the post** ("November 2026 on *Name*", "*Name* wrapped") is your Jellyfin server's name: Dashboard >
  General > Server name. `plan` shows it.
- **The sender's name and picture** in Discord are the webhook's own: channel settings > Integrations > Webhooks, pick
  the webhook, set its name (for example your server's name) and upload your logo.
- **When it posts:** `POST_HOUR` and the container's `TZ`.

**Can I post to Slack, ntfy or email?** Use `WEBHOOK_FORMAT=generic` and a bridge such as Apprise, or your own code
reading the JSON.

## Go further

The quick start above is the whole app; nothing here is needed to use it. When you want more:

- **Tune it:** every setting is in [Settings](#settings) and [.env.example](.env.example).
- **Build it into your own dashboard:** [docs/contracts.md](docs/contracts.md): the summary document, for your own page or bot (`WEBHOOK_FORMAT=generic`).
- **Change what it does:** open this repository in a coding agent and ask for the change; its `adapt` skill
  (`.claude/skills/adapt/`) keeps the safety checks in place. How the code is laid out: [docs/architecture.md](docs/architecture.md).
- **Wire it into a whole server**, next to the other Lombo-Forge apps, the way the author's is:
  [the map](https://github.com/Lombo-Forge/lombo/blob/main/docs/integrate.md).

## Contributing and licence

Contribution, security and conduct rules come from the [Lombo-Forge organisation](https://github.com/Lombo-Forge/.github). Licensed under [GPL-3.0](LICENSE). Credits are in [NOTICE.md](NOTICE.md). Not affiliated with or endorsed by the Jellyfin project or the Playback Reporting plugin's authors.
