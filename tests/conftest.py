"""A fake Jellyfin (with a fake Playback Reporting plugin backed by a real SQLite table) and a fake webhook,
on localhost, so tests need no real server. The answers have the shape the real plugin 19.0.0.0 gives
(docs/architecture.md): HTTP 200, "colums" (sic), every value as text, errors in "message"."""

import json
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

SAM = "9f98188ca78d4ce1a82354e6feacc70d"
ALEX = "b852cabbab1f4dd08f46f85170eb47ad"


class Fake:
    def __init__(self):
        self.requests: list[dict] = []
        self.key = "good-key"
        self.plugin = True
        self.plugin_status = "Active"
        self.keep_months = 3
        self.hook_status = 204
        self.users = [{"Name": "Sam", "Id": SAM}, {"Name": "Alex", "Id": ALEX}]
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute(
            "CREATE TABLE PlaybackActivity (DateCreated DATETIME NOT NULL, UserId TEXT, ItemId TEXT, ItemType TEXT,"
            " ItemName TEXT, PlaybackMethod TEXT, ClientName TEXT, DeviceName TEXT, PlayDuration INT)"
        )
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _reply(self, code, payload=None):
                data = json.dumps(payload if payload is not None else {}).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _authed(self):
                return self.headers.get("Authorization") == f'MediaBrowser Token="{outer.key}"'

            def do_GET(self):
                outer.requests.append({"method": "GET", "path": self.path})
                if self.path == "/System/Info/Public":
                    return self._reply(200, {"ServerName": "Example", "Version": "12.4.0"})
                if not self._authed():
                    return self._reply(401)
                plugins = [{"Name": "TMDb", "Version": "12.4.0.0", "Status": "Active"}]
                if outer.plugin:
                    plugins.append({"Name": "Playback Reporting", "Version": "19.0.0.0", "Status": outer.plugin_status})
                routes = {
                    "/System/Info": {"ServerName": "Example"},
                    "/Plugins": plugins,
                    "/Users": outer.users,
                    "/System/Configuration/playback_reporting": {"MaxDataAge": outer.keep_months},
                }
                if self.path in routes:
                    return self._reply(200, routes[self.path])
                return self._reply(404)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"null")
                outer.requests.append({"method": "POST", "path": self.path, "body": body})
                if self.path == "/hook":
                    return self._reply(outer.hook_status)
                if not self._authed():
                    return self._reply(401)
                if self.path != "/user_usage_stats/submit_custom_query" or not outer.plugin:
                    return self._reply(404)
                try:
                    cur = outer.db.execute(body["CustomQueryString"])
                except sqlite3.Error as e:
                    failed = {"colums": [], "results": [], "message": f"Error Running Query</br>{e}<pre>"}
                    return self._reply(200, failed)
                cols = [d[0] for d in cur.description or []]
                rows = [["" if v is None else str(v) for v in r] for r in cur.fetchall()]
                return self._reply(200, {"colums": cols, "results": rows, "message": ""})

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def play(self, when, user, item_type, name, seconds):
        self.db.execute(
            "INSERT INTO PlaybackActivity VALUES (?, ?, 'item', ?, ?, 'DirectPlay', 'web', 'web', ?)",
            (when + " 20:00:00.0000000", user, item_type, name, seconds),
        )

    def posts(self):
        return [r for r in self.requests if r["method"] == "POST" and r["path"] == "/hook"]

    def queries(self):
        return [r["body"]["CustomQueryString"] for r in self.requests if r["path"].startswith("/user_usage_stats")]


@pytest.fixture
def fake():
    f = Fake()
    yield f
    f.server.shutdown()
    f.server.server_close()
    f.db.close()


@pytest.fixture
def env(fake, tmp_path):
    return {
        "LOMBO_WRAPPED_JELLYFIN_URL": fake.url,
        "LOMBO_WRAPPED_JELLYFIN_API_KEY": "good-key",
        "LOMBO_WRAPPED_WEBHOOK_URL": fake.url + "/hook",
        "LOMBO_WRAPPED_STATE_FILE": str(tmp_path / "state.json"),
    }


@pytest.fixture
def november(fake):
    """The numbers from the source's own wrapped test: November has 12 h by two people, October 5 h."""
    fake.play("2026-11-03", SAM, "Episode", "Example Show - s01e01 - Pilot", 36000)  # a Tuesday
    fake.play("2026-11-04", ALEX, "Movie", "Example Movie", 7200)
    fake.play("2026-10-01", SAM, "Movie", "Example Movie", 18000)
    return fake
