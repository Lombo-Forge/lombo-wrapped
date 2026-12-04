"""Command line: doctor, plan, run. Talks to the outside world; core.py decides.

lombo-wrapped doctor                  check the settings, Jellyfin and the Playback Reporting plugin; exit 1 on failure
lombo-wrapped plan [--month YYYY-MM]  show the post that would go out now (or for that month); changes nothing
lombo-wrapped run [--loop]            post it when due (only when DRY_RUN=false); --loop repeats every INTERVAL_SECONDS
"""

import argparse
import os
import sys
import time
from collections.abc import Callable
from datetime import date, datetime
from typing import Any

from . import __version__, core, notify, state
from .config import Config, ConfigError, from_env
from .jellyfin import NO_PLUGIN, Jellyfin, JellyfinError

KEEP_FOR_A_YEAR = 24  # months: the year post and the year before it, for the comparison


def _client(cfg: Config) -> Jellyfin:
    return Jellyfin(cfg.jellyfin_url, cfg.jellyfin_api_key)


def doctor(cfg: Config) -> int:
    jf = _client(cfg)
    ok = True

    def reachable() -> str:
        info = jf.public_info()
        return f"{info.get('ServerName')} {info.get('Version')}"

    def key_accepted() -> str:
        jf.info()
        return "yes"

    def plugin() -> str:
        p = jf.plugin()
        if p is None:
            raise JellyfinError(NO_PLUGIN + ", so there is nothing to sum up. Install it, then restart Jellyfin.")
        if p.get("Status") != "Active":
            raise JellyfinError(f"installed but {p.get('Status')}; restart Jellyfin or reinstall the plugin")
        return f"version {p.get('Version')}, active"

    def plays() -> str:
        first, count = jf.first_play()
        return f"{count} recorded" + (f" since {first}" if first else " (none yet: watch something first)")

    def users() -> str:
        return f"{len(jf.users())} found"

    checks: list[tuple[str, Callable[[], str]]] = [
        ("Jellyfin reachable", reachable),
        ("API key accepted", key_accepted),
        ("Playback Reporting plugin", plugin),
        ("plays", plays),
        ("users", users),
    ]
    for label, check in checks:
        try:
            print(f"[ ok ] {label}: {check()}")
        except JellyfinError as e:
            print(f"[FAIL] {label}: {e}")
            ok = False
    try:
        months = jf.keep_months()
        if months == -1 or months >= KEEP_FOR_A_YEAR:
            print(f"[ ok ] plugin keeps: {'everything' if months == -1 else f'{months} months'}")
        else:
            print(
                f"[WARN] plugin keeps: {months} months. The yearly post needs {KEEP_FOR_A_YEAR} or more "
                "(Playback Reporting settings in Jellyfin's dashboard); monthly posts are fine."
            )
    except JellyfinError as e:
        print(f"[WARN] plugin keeps: could not read it ({e})")
    if cfg.webhook_url:
        print(f"[ ok ] webhook: set, format {cfg.webhook_format}")
    else:
        print("[ ok ] webhook: not set (nothing is posted)")
    if state.writable(cfg.state_file):
        last = state.last_posted(cfg.state_file) or "nothing yet"
        print(f"[ ok ] state file: {cfg.state_file} (last posted: {last})")
    else:
        print(f"[FAIL] state file: cannot write {cfg.state_file}. Mount a writable folder at /data.")
        ok = False
    print(f"[ ok ] mode: {'dry run (nothing is posted)' if cfg.dry_run else 'LIVE'}")
    return 0 if ok else 1


def summaries(cfg: Config, jf: Jellyfin, month: date) -> list[dict[str, Any]]:
    """Every summary for that month's post. Any failed read raises, so nothing partial goes out."""
    names = jf.users()
    first, _ = jf.first_play()
    out = []
    for p in core.periods(month):
        out.append(
            core.summarize(
                p,
                jf.plays(p.start, p.end),
                jf.total_seconds(p.prev_start, p.prev_end),
                names,
                first,
                cfg.show_viewers,
            )
        )
    return out


def _server(jf: Jellyfin) -> str:
    return str(jf.public_info().get("ServerName") or "Jellyfin")


def plan(cfg: Config, month: str | None, now: datetime) -> int:
    jf = _client(cfg)
    try:
        target = core.parse_month(month) if month else core.month_start(now.date(), 1)
    except ValueError as e:
        print(f"[FAIL] --month: {e}", file=sys.stderr)
        return 2
    server = _server(jf)
    print("\n\n".join(core.text(s, server) for s in summaries(cfg, jf, target)))
    if not month:
        is_due, why = core.due(now, cfg.post_hour, cfg.post_until_day, state.last_posted(cfg.state_file))
        print(f"\nDue now: {'yes' if is_due else f'no ({why})'}")
    return 0


def run_once(cfg: Config, now: datetime) -> None:
    is_due, why = core.due(now, cfg.post_hour, cfg.post_until_day, state.last_posted(cfg.state_file))
    if not is_due:
        print(f"not due: {why}")
        return
    jf = _client(cfg)
    server = _server(jf)
    sums = summaries(cfg, jf, core.parse_month(why))
    labels = ", ".join(s["label"] for s in sums)
    if cfg.dry_run or not cfg.webhook_url:
        print("\n\n".join(core.text(s, server) for s in sums))
        print("dry run: nothing posted" if cfg.dry_run else "no webhook set: nothing posted")
        return
    if not state.writable(cfg.state_file):  # check first: a post that cannot be recorded would repeat every round
        raise state.StateError(f"cannot write {cfg.state_file}. Mount a writable folder at /data.")
    body = (core.discord_body if cfg.webhook_format == "discord" else core.generic_body)(sums, server)
    notify.send(cfg.webhook_url, body)
    state.save(cfg.state_file, why)  # only after the webhook accepted it, so a failure is retried next round
    print(f"posted {labels}")


def main(argv: list[str] | None = None, env: dict[str, str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="lombo-wrapped", description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor")
    pl = sub.add_parser("plan")
    pl.add_argument("--month", help="sum up this month (YYYY-MM) instead of last month")
    run = sub.add_parser("run")
    run.add_argument("--loop", action="store_true")
    args = p.parse_args(argv)

    try:
        cfg = from_env(dict(os.environ) if env is None else env)
    except ConfigError as e:
        print(f"[FAIL] settings: {e}", file=sys.stderr)
        return 2

    try:
        if args.cmd == "doctor":
            return doctor(cfg)
        if args.cmd == "plan":
            return plan(cfg, args.month, datetime.now())
        while True:
            try:
                run_once(cfg, datetime.now())
            except (JellyfinError, notify.NotifyError, state.StateError) as e:
                print(f"[FAIL] {e}", file=sys.stderr)  # a loop survives one bad round
                if not args.loop:
                    return 1
            if not args.loop:
                return 0
            time.sleep(cfg.interval_seconds)
    except JellyfinError as e:
        print(f"[FAIL] {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
