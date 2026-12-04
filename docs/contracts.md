# Contracts other programs may rely on

## Contents

- [The summary document](#the-summary-document)
- [The webhook bodies](#the-webhook-bodies)
- [What a version bump means](#what-a-version-bump-means)

Everything below is a promise to other programs (a bot that reads the generic webhook, a dashboard). If you change
it, change this file in the same pull request.

## The summary document

```json
{"period": "2026-11", "label": "November 2026", "start": "2026-11-01", "end": "2026-12-01",
 "hours": 12, "change_pct": 140, "people": 2, "busiest_day": "Tuesday",
 "titles": [{"title": "Example Show", "hours": 11.0, "people": 1}],
 "viewers": [{"name": "Sam", "hours": 10}], "data_since": null}
```

- `hours` is rounded to a whole hour; title hours to one decimal. A title that would show as 0.0 h is left out.
- `change_pct` is `null` when the period before had under an hour, or when the plugin's data starts after the
  period before began (the comparison would mislead).
- `busiest_day` is the weekday with the most watch time, `null` when nothing was watched.
- `viewers` is empty when `SHOW_VIEWERS` is false; a viewer who would show as 0 h is left out.
- `data_since` is the day of the oldest recorded play when it is after `start` (the period is only partly
  recorded), else `null`.

## The webhook bodies

- `discord`: `{"content": "**<server> wrapped**", "embeds": [one embed per summary]}`. Each embed has the title
  `<label> on <server>` and the fields Watched, People, Busiest day, Most watched and Top viewers.
- `generic`: `{"version": 1, "server": "<server>", "text": "<all summaries as text>", "periods": [summary, ...]}`.

`<server>` is Jellyfin's server name (`ServerName` from `/System/Info/Public`).

## What a version bump means

Fields can be added to the summary document and the generic body at any time. Removing or renaming one, or changing
what it means, needs a new `version` in the generic body and is named in the release notes.
