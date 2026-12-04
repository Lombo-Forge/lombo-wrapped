---
name: troubleshoot
description: Diagnose LomboWrapped problems from doctor, plan and run output. Use when the app fails to start, doctor shows FAIL, the post does not arrive, or the numbers look wrong.
---

# Troubleshoot LomboWrapped

Start with `lombo-wrapped doctor`. Each line says what failed. The full table is in `docs/troubleshooting.md`.

| You see | It means | Fix |
|---|---|---|
| `[FAIL] settings: LOMBO_WRAPPED_X ...` (exit 2) | A setting is missing or invalid. The message names it. | Fix that variable in `.env`; restart the container. |
| `Jellyfin reachable: ... <urlopen error>` | The app cannot reach Jellyfin at that URL. | Use the compose service name or the machine's LAN address; check the port and the shared network. |
| `API key accepted: /System/Info: HTTP 401` | Jellyfin refused the key. | Create a new key (Dashboard, API Keys) and update `.env`. |
| `Playback Reporting plugin: ... not installed` / `HTTP 404, the Playback Reporting plugin...` | No plugin, or it did not load. | Install it from the catalogue and restart Jellyfin. |
| `plays: ... HTTP 403` | Not an admin key. | Use a key from Dashboard, API Keys. |
| `plays: 0 recorded` | Nothing recorded yet. | Watch something for over 20 seconds; the plugin records from its install on. |
| `run` says `not due: ...` | Before `POST_HOUR`, past `POST_UNTIL_DAY`, or already posted. | Expected. To post again, delete the state file (within the window). |
| `dry run: nothing posted` / `no webhook set` | Safe defaults. | Set `LOMBO_WRAPPED_DRY_RUN=false` / `LOMBO_WRAPPED_WEBHOOK_URL`. |
| `[FAIL] webhook failed: HTTP 400` | The webhook refused the body. | Discord needs `WEBHOOK_FORMAT=discord`. The month is retried next round. |
| A show listed once per episode | The plugin's `ItemName` is not `Show - s01e02 - Name`. | Open an issue with the shape of the name (no personal details). |

Logs: `docker compose logs --tail 100 lombo-wrapped`. In loop mode a failed round is logged and the next
one still runs, so look for `[FAIL]` lines. When you report a bug, include `doctor` output with the
key and webhook URL removed.
