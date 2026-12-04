# AGENTS.md

Notes for an AI coding agent (or a person) working in this repo. `CLAUDE.md` pulls this file in.

## Contents

- [What this is](#what-this-is)
- [Layout](#layout)
- [Rules](#rules)
- [Test](#test)
- [Working efficiently](#working-efficiently)
- [Skills](#skills-claudeskills)

## What this is

LomboWrapped is a small Python 3.12 program that runs beside a Jellyfin server. On the first days of a month it
reads last month's plays from Jellyfin's Playback Reporting plugin and posts a summary to a webhook (Discord or
generic JSON); after December it adds the year. Each month is posted once. Standard library only (add a dependency
only when it clearly earns its place). The contracts are in `docs/architecture.md` and `docs/contracts.md`.

## Layout

| Path | What |
|---|---|
| `src/lombo_wrapped/core.py` | The decisions. Pure: no network, disk or clock. `periods()`, `due()`, `summarize()`, `title_key()`, the message bodies. |
| `src/lombo_wrapped/jellyfin.py` | The Jellyfin client and the plugin's query endpoint (`query()`, `plays()`, `total_seconds()`, `first_play()`). |
| `src/lombo_wrapped/state.py` | The JSON state file (last month posted). |
| `src/lombo_wrapped/notify.py` | Posts a JSON body to the webhook. |
| `src/lombo_wrapped/config.py` | Settings from `LOMBO_WRAPPED_*` environment variables, `SETTINGS`. |
| `src/lombo_wrapped/cli.py` | `doctor`, `plan`, `run`. The only place that prints or reads the clock. |
| `tests/` | pytest, with a fake Jellyfin whose fake Playback Reporting plugin runs the SQL on a real SQLite table (`conftest.py`). |
| `scripts/leak-check.sh` | Fails when private or personal strings appear. CI runs it. |
| `docs/` | One topic per file, each with a `## Contents` list. |

## Rules

- **Keep `core.py` pure.** If a rule needs data, pass it in.
- **Safe by default.** `DRY_RUN` defaults to true and a dry run writes nothing. `plan` never posts or writes.
- **Never post on partial data.** Any failed read fails the round; the month is recorded only after the webhook
  accepted the post, and the state file is checked as writable before posting.
- **Only `SELECT` goes to the plugin.** Its endpoint runs any SQL, writes included. The only values in a query are
  dates formatted by `jellyfin._day()`; never put text from outside into SQL.
- **A new setting** goes in `config.py` (validated, message names the variable), `SETTINGS`, `.env.example` (a test
  keeps them in sync), the README table and `docs/architecture.md`.
- **A change to the summary or the generic body** is a contract change: update `docs/contracts.md` in the same PR.
- **Never put private details in the repo:** real hostnames, IPs, webhook URLs, keys, names, local paths. Use
  `jellyfin.example.com`, `changeme`. `scripts/leak-check.sh` enforces it; patterns live in `scripts/leak-patterns.txt`.
- Plain language in docs and messages. Never imply the Jellyfin project or the plugin's authors made this.
- The Lombo look (every icon has the Lombo L) is in `docs/branding.md`.

## Test

```sh
pip install -e '.[dev]'
pre-commit install            # once: runs the checks below before every commit
pre-commit run --all-files    # ruff lint + format, strict mypy, file hygiene, leak check
pytest -q --cov               # tests with coverage (the gate is `fail_under` in pyproject.toml)
```

These are the same checks CI runs (one config: `.pre-commit-config.yaml` and `pyproject.toml`), so what passes
locally passes there. The tooling is the same in every Lombo-Forge repo: ruff for lint and format, strict mypy,
pytest. Do not loosen a rule to make a change pass; fix the code, or say why in a comment next to a narrow `noqa`.

Without Python installed: `docker run --rm -v "$PWD:/w" -w /w python:3.12-slim sh -c "pip install -q -e '.[dev]' && pytest -q"`.
Tests use a fake server; before claiming a Jellyfin or plugin behaviour works, check it against a throwaway
Jellyfin container with the plugin installed from the catalogue, never someone's real server.

## Working efficiently

- Optional tools that live in your own profile, not in this repo. Skip any you do not have.
- Graphify: build the code-only graph with `graphify update .` (never `/graphify .`, which costs tokens) and run
  `graphify query "<question>"` before grepping. `graphify-out/` is generated and gitignored; INFERRED edges are guesses.
- Ponytail: the smallest change that fully solves the task. Keep diffs small and focused.

## Skills (`.claude/skills/`)

- `install-into-my-stack`: install the plugin and the app, and run `doctor`.
- `troubleshoot`: read `doctor`, `plan` and `run` output.
- `adapt`: change what the post says, when it goes out, or its settings safely.
- `ship-a-change`, `release`: get a change into `main`; cut a release.
