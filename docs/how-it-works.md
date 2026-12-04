# How it works

## Contents

- [The round](#the-round)
- [What a post says](#what-a-post-says)
- [When it posts](#when-it-posts)
- [The year post](#the-year-post)
- [What it remembers](#what-it-remembers)
- [Where the numbers come from](#where-the-numbers-come-from)

## The round

Each round (`run`, or every `LOMBO_WRAPPED_INTERVAL_SECONDS` with `run --loop`):

1. Read the state file: which month was posted last.
2. Is last month's post due now? (See [When it posts](#when-it-posts).) If not, print why and stop.
3. Ask Jellyfin's Playback Reporting plugin for every play in last month and the month before, and the names of
   the users.
4. `core.summarize()` turns the plays into the numbers below.
5. Post them to the webhook, then write the month into the state file.

If any read fails, nothing is posted and nothing is recorded, so the next round tries again. If the webhook refuses
the post, the month is not recorded either. Before posting, it checks that the state file can be written, so a post
can never repeat every hour because it could not be recorded.

## What a post says

For last month, on the whole server:

- **Watched**: hours watched, and the change against the month before (`up 12%`). The change is left out when the
  month before had under an hour, or when the plugin had not recorded all of it.
- **People**: how many people watched anything.
- **Busiest day**: the weekday with the most watch time.
- **Most watched**: the top three titles with their hours and how many people watched. A show counts as one title
  (all its episodes are added up). Something watched for only a few minutes is left out.
- **Top viewers**: the three people who watched most, with their hours. Set `LOMBO_WRAPPED_SHOW_VIEWERS=false` to
  leave names out.
- A note when the plugin's records start after the month began ("Plays are recorded from 2026-10-03 only").

Discord gets an embed; the `generic` format gets the same numbers as JSON plus a plain `text` field
([contracts.md](contracts.md)).

## When it posts

- From `LOMBO_WRAPPED_POST_HOUR` (default 10, in the container's time zone: set `TZ`) on the 1st of the month.
- A post missed on the 1st (the app was down) is still sent up to `LOMBO_WRAPPED_POST_UNTIL_DAY` (default the 7th).
  After that, the month is skipped: an old summary in the middle of a month would only confuse people.
- Each month is posted once.

## The year post

After December, the post has a second part for the whole year, compared with the year before. The plugin keeps
only 3 months of plays by default, so raise its retention (the Playback Reporting settings page in Jellyfin's
dashboard) to at least 24 months, or forever, if you want a full year. `doctor` warns when it is lower. A year that
was only partly recorded says so in the post and shows no change.

## What it remembers

One small JSON file, `LOMBO_WRAPPED_STATE_FILE` (default `/data/state.json`): `{"last_posted": "2026-11"}`. Delete it
to post last month again (within the posting window). A missing or damaged file means "nothing posted yet". A dry
run never writes it.

## Where the numbers come from

The [Playback Reporting](https://github.com/jellyfin/jellyfin-plugin-playbackreporting) plugin, installed from
Jellyfin's own plugin catalogue, records each play with its user, title and how long it played. LomboWrapped reads
those records; it keeps no history of its own. Watch time is the duration the plugin recorded for each play.
Plays from before the plugin was installed are not known.
