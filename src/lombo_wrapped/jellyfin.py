"""A small Jellyfin client, standard library only, including the Playback Reporting plugin's query endpoint.

Authentication uses an API key (Jellyfin: Dashboard > API Keys) in the Authorization header.
Every failure becomes a JellyfinError with a short message, so callers print it instead of crashing.
"""

import json
import urllib.error
import urllib.request
from datetime import date
from typing import Any, cast

from .core import Play

PLUGIN_NAME = "Playback Reporting"
QUERY_PATH = "/user_usage_stats/submit_custom_query"
NO_PLUGIN = "the Playback Reporting plugin is not installed or not running (Dashboard > Plugins > Catalog)"


class JellyfinError(Exception):
    """A request failed. The message names the path and the reason."""


class Jellyfin:
    def __init__(self, base_url: str, api_key: str, timeout: float = 30):
        self.base = base_url.rstrip("/")
        self.key = api_key
        self.timeout = timeout

    def _call(self, path: str, body: Any = None, auth: bool = True) -> Any:
        data = None if body is None else json.dumps(body).encode()
        # S310 is silenced here and below: config.py only accepts http(s) URLs.
        req = urllib.request.Request(self.base + path, data=data)  # noqa: S310
        if data is not None:
            req.add_header("Content-Type", "application/json")
        if auth:
            req.add_header("Authorization", f'MediaBrowser Token="{self.key}"')
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:  # noqa: S310
                return json.load(resp)
        except urllib.error.HTTPError as e:
            e.close()
            if e.code == 404 and path == QUERY_PATH:
                raise JellyfinError(f"{path}: HTTP 404, {NO_PLUGIN}") from e
            raise JellyfinError(f"{path}: HTTP {e.code}") from e
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise JellyfinError(f"{path}: {e}") from e

    def public_info(self) -> dict[str, Any]:
        """Server name and version. Needs no key, so it tells 'unreachable' apart from 'bad key'."""
        return cast(dict[str, Any], self._call("/System/Info/Public", auth=False))

    def info(self) -> dict[str, Any]:
        """Needs a valid key."""
        return cast(dict[str, Any], self._call("/System/Info"))

    def plugin(self) -> dict[str, Any] | None:
        """The Playback Reporting entry of /Plugins, or None when it is not installed."""
        found = [p for p in self._call("/Plugins") if p.get("Name") == PLUGIN_NAME]
        return cast(dict[str, Any], found[0]) if found else None

    def keep_months(self) -> int:
        """How many months the plugin keeps (-1 = forever). Its own default is 3."""
        conf = self._call("/System/Configuration/playback_reporting")
        try:
            return int(conf.get("MaxDataAge", 3))
        except (TypeError, ValueError, AttributeError) as e:
            raise JellyfinError(f"/System/Configuration/playback_reporting: unexpected answer {conf!r:.80}") from e

    def users(self) -> dict[str, str]:
        """User id -> name, ids as the plugin stores them (32 hex digits, no dashes)."""
        return {str(u["Id"]).replace("-", "").lower(): str(u.get("Name", "")) for u in self._call("/Users")}

    def query(self, sql: str) -> list[dict[str, str]]:
        """Run one SELECT on the plugin's PlaybackActivity table. Rows come back as column -> text."""
        if not sql.lstrip().upper().startswith("SELECT "):
            raise ValueError("only SELECT statements are sent to the plugin")
        ans = self._call(QUERY_PATH, {"CustomQueryString": sql, "ReplaceUserId": False})
        if not isinstance(ans, dict) or not isinstance(ans.get("results"), list):
            raise JellyfinError(f"{QUERY_PATH}: unexpected answer")
        cols = ans.get("colums") or ans.get("columns") or []
        if not cols:  # a failed query is still HTTP 200, with the error in "message"
            msg = str(ans.get("message", "")).split("<pre>")[0].replace("</br>", ": ").strip() or "no columns"
            raise JellyfinError(f"{QUERY_PATH}: {msg}")
        return [dict(zip(cols, row, strict=True)) for row in ans["results"]]

    def plays(self, start: date, end: date) -> list[Play]:
        """Watch time per user, title and day in [start, end)."""
        rows = self.query(
            "SELECT UserId, ItemType, ItemName, substr(DateCreated, 1, 10) AS Day, SUM(PlayDuration) AS Seconds "  # noqa: S608
            f"FROM PlaybackActivity WHERE DateCreated >= '{_day(start)}' AND DateCreated < '{_day(end)}' "
            "GROUP BY UserId, ItemType, ItemName, Day"
        )
        try:
            return [
                Play(
                    str(r["UserId"]).replace("-", "").lower(),
                    r["ItemType"] or "",
                    r["ItemName"] or "",
                    date.fromisoformat(r["Day"]),
                    float(r["Seconds"] or 0),
                )
                for r in rows
            ]
        except (KeyError, TypeError, ValueError) as e:
            raise JellyfinError(f"{QUERY_PATH}: a row could not be read ({e})") from e

    def total_seconds(self, start: date, end: date) -> float:
        rows = self.query(
            "SELECT SUM(PlayDuration) AS Seconds FROM PlaybackActivity "  # noqa: S608 (only _day() values)
            f"WHERE DateCreated >= '{_day(start)}' AND DateCreated < '{_day(end)}'"
        )
        try:
            return float(rows[0]["Seconds"] or 0) if rows else 0.0
        except ValueError as e:
            raise JellyfinError(f"{QUERY_PATH}: unexpected total ({e})") from e

    def first_play(self) -> tuple[date | None, int]:
        """The day of the oldest recorded play (None when there are none) and how many plays there are."""
        rows = self.query("SELECT MIN(DateCreated) AS First, COUNT(*) AS Plays FROM PlaybackActivity")
        try:
            first = rows[0]["First"] if rows else ""
            return (date.fromisoformat(first[:10]) if first else None), int(rows[0]["Plays"] or 0) if rows else 0
        except ValueError as e:
            raise JellyfinError(f"{QUERY_PATH}: unexpected answer ({e})") from e


def _day(d: date) -> str:
    """The only values put into SQL: a real date, formatted here, never text from outside."""
    if not isinstance(d, date):
        raise TypeError("a date is required")
    return d.isoformat()
