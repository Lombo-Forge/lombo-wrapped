---
name: install-into-my-stack
description: Help a user install LomboWrapped (and the Playback Reporting plugin it reads) next to their own Jellyfin server and verify it with doctor. Use when someone asks to set it up, install it, or add it to their compose file or server.
---

# Install LomboWrapped into the user's stack

Ask, one question at a time, and use their answers (never assume a layout):

1. **Is the Playback Reporting plugin installed?** If not: Jellyfin, Dashboard, Plugins, Catalog, Playback Reporting,
   install, restart Jellyfin. It only records plays from then on, so the first useful post is the month after.
   For a year post, raise its retention to 24 months or more in its settings page (default 3).
2. **How do you run Jellyfin?** Docker compose, a single `docker run`, or installed directly on the machine?
   - Compose: add the `lombo-wrapped` service from `compose.example.yaml` to their file and join Jellyfin's network, so the URL can be `http://<jellyfin service name>:8096`.
   - Docker run or direct install: use the machine's address and port instead, e.g. `http://192.0.2.10:8096` (use their real one, only in their own `.env`).
3. **Create an API key:** Jellyfin, Dashboard, API Keys, +. Name it after the app. It is an admin key; the plugin's query endpoint needs one.
4. **Where should it post?** A Discord channel webhook (`WEBHOOK_FORMAT=discord`) or anything else that takes JSON (`generic`). Should viewers' names be shown (`SHOW_VIEWERS`)?
5. **Time zone:** set `TZ` in the compose service so `POST_HOUR` is their local hour.
6. **Write `.env`** from `.env.example`. Keep `LOMBO_WRAPPED_DRY_RUN=true`. `.env` is git-ignored; never print the key or the webhook back. `mkdir data && sudo chown 999 data`.
7. **Start it and run the check:** `docker compose up -d`, then `docker compose exec lombo-wrapped lombo-wrapped doctor`. Every line must say `ok` (`[WARN] plugin keeps` is fine for monthly posts).
8. **Show the post:** `lombo-wrapped plan` (or `plan --month YYYY-MM` for a month with plays). Walk through it with the user.
9. **Go live only when they say so:** set `LOMBO_WRAPPED_DRY_RUN=false` and restart. Logs: `docker compose logs lombo-wrapped`.

If `doctor` fails, read the `troubleshoot` skill.
