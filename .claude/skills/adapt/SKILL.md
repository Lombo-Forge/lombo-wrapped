---
name: adapt
description: Change what LomboWrapped posts, when it posts, its settings or its webhook format without breaking it. Use when the user wants different numbers, wording, timing, a new setting or a different alert target.
---

# Adapt LomboWrapped

1. **Change the numbers or the wording:** `summarize()`, `text()` and the body builders in `core.py`. Write the
   test first in `tests/test_core.py` with plain `Play` rows, watch it fail, then change the code. Keep `core.py`
   free of network, disk and clock. A change to the summary document or the generic body is a contract change:
   update `docs/contracts.md` in the same pull request.
2. **Change when it posts:** `due()` in `core.py`, tested in `tests/test_core.py::test_due`.
3. **Add a setting:** read and validate it in `config.py` (the error must name the variable), add it to `SETTINGS`,
   a commented line to `.env.example`, a row in the README table and in `docs/architecture.md`, and a bad-value
   case in `tests/test_app.py`.
4. **Read more from the plugin:** add a method to `jellyfin.py` that calls `query()` with a `SELECT` whose only
   values come from `_day()`. Never put user text into SQL: the plugin's endpoint runs anything, writes included.
   The fake plugin in `tests/conftest.py` runs the SQL on a real SQLite table, so most queries need no fake change.
   Check the query against a throwaway Jellyfin with the plugin before relying on it.
5. **Another webhook shape:** add a body builder in `core.py`, a value in `FORMATS` in `config.py`, and the choice
   in `cli.run_once()`. Keep `notify.send()` as is.
6. **Run:** `pre-commit run --all-files` and `pytest -q --cov`. Both must pass.
7. **Stay safe:** `DRY_RUN` stays true by default, a dry run and `plan` write nothing, and a month is recorded only
   after the webhook accepted the post.
