import json
import re
from datetime import date, datetime
from pathlib import Path

import pytest

from conftest import ALEX, SAM
from lombo_wrapped import cli, notify, state
from lombo_wrapped.cli import main
from lombo_wrapped.config import PREFIX, SETTINGS, ConfigError, from_env
from lombo_wrapped.jellyfin import Jellyfin, JellyfinError

ROOT = Path(__file__).resolve().parents[1]


def test_config_defaults_are_safe(env):
    cfg = from_env(env)
    assert cfg.dry_run is True
    assert (cfg.webhook_format, cfg.show_viewers, cfg.post_hour, cfg.post_until_day) == ("discord", True, 10, 7)
    assert cfg.interval_seconds == 3600
    assert from_env({k: v for k, v in env.items() if "STATE" not in k}).state_file == "/data/state.json"


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("LOMBO_WRAPPED_JELLYFIN_URL", "jellyfin:8096"),
        ("LOMBO_WRAPPED_JELLYFIN_API_KEY", "changeme"),
        ("LOMBO_WRAPPED_WEBHOOK_URL", "ftp://x"),
        ("LOMBO_WRAPPED_WEBHOOK_FORMAT", "slack"),
        ("LOMBO_WRAPPED_SHOW_VIEWERS", "nope"),
        ("LOMBO_WRAPPED_POST_HOUR", "24"),
        ("LOMBO_WRAPPED_POST_UNTIL_DAY", "0"),
        ("LOMBO_WRAPPED_POST_UNTIL_DAY", "31"),
        ("LOMBO_WRAPPED_INTERVAL_SECONDS", "5"),
        ("LOMBO_WRAPPED_INTERVAL_SECONDS", "soon"),
    ],
)
def test_config_rejects_bad_values_and_names_the_setting(env, name, value):
    with pytest.raises(ConfigError, match=name):
        from_env({**env, name: value})


def test_env_example_matches_config():
    listed = set(re.findall(rf"^#?\s*{PREFIX}([A-Z0-9_]+)=", (ROOT / ".env.example").read_text(), re.M))
    assert listed == set(SETTINGS)
    used = set(re.findall(r'get\("([A-Z0-9_]+)"', (ROOT / "src/lombo_wrapped/config.py").read_text()))
    assert used == set(SETTINGS)


def test_client_reads_the_plugin(fake, november):
    jf = Jellyfin(fake.url, "good-key")
    plays = jf.plays(date(2026, 11, 1), date(2026, 12, 1))
    assert {(p.user_id, p.item_type, p.item_name, p.day, p.seconds) for p in plays} == {
        (SAM, "Episode", "Example Show - s01e01 - Pilot", date(2026, 11, 3), 36000.0),
        (ALEX, "Movie", "Example Movie", date(2026, 11, 4), 7200.0),
    }
    assert jf.total_seconds(date(2026, 10, 1), date(2026, 11, 1)) == 18000
    assert jf.total_seconds(date(2020, 1, 1), date(2020, 2, 1)) == 0  # SUM of nothing comes back empty
    assert jf.first_play() == (date(2026, 10, 1), 3)
    assert jf.users() == {SAM: "Sam", ALEX: "Alex"}
    assert jf.keep_months() == 3
    assert all(q.startswith("SELECT ") for q in fake.queries())


def test_client_failures_are_short_messages(fake):
    jf = Jellyfin(fake.url, "good-key")
    with pytest.raises(JellyfinError, match="no such column"):
        jf.query("SELECT nope FROM PlaybackActivity")
    with pytest.raises(ValueError, match="only SELECT"):
        jf.query("DELETE FROM PlaybackActivity")
    with pytest.raises(TypeError):
        jf.plays("2026-11-01' OR 1=1 --", date(2026, 12, 1))  # type: ignore[arg-type]
    fake.plugin = False
    with pytest.raises(JellyfinError, match="Playback Reporting plugin is not installed"):
        jf.first_play()
    with pytest.raises(JellyfinError, match="HTTP 401"):
        Jellyfin(fake.url, "wrong").info()
    with pytest.raises(JellyfinError):
        Jellyfin("http://127.0.0.1:1", "k", timeout=1).public_info()


def test_a_row_that_cannot_be_read_fails_the_round(fake):
    fake.play("2026-11-03", SAM, "Movie", "X", 60)
    fake.db.execute("UPDATE PlaybackActivity SET DateCreated = '2026-11-xx 20:00'")
    with pytest.raises(JellyfinError, match="row could not be read"):
        Jellyfin(fake.url, "good-key").plays(date(2000, 1, 1), date(2100, 1, 1))


def test_notify_posts_json(fake):
    notify.send(fake.url + "/hook", {"text": "hello"})
    assert fake.posts()[0]["body"] == {"text": "hello"}
    fake.hook_status = 400
    with pytest.raises(notify.NotifyError, match="HTTP 400"):
        notify.send(fake.url + "/hook", {"text": "x"})
    with pytest.raises(notify.NotifyError):
        notify.send("http://127.0.0.1:1/hook", {}, timeout=1)


def test_state_file(tmp_path):
    path = str(tmp_path / "sub" / "state.json")
    assert state.last_posted(path) is None
    assert state.writable(str(tmp_path / "x.json"))
    state.save(path, "2026-11")
    assert state.last_posted(path) == "2026-11"
    Path(path).write_text("[1, 2")
    assert state.last_posted(path) is None  # a damaged file means nothing posted yet
    Path(path).write_text("[]")
    assert state.last_posted(path) is None
    blocker = tmp_path / "file"
    blocker.write_text("")
    with pytest.raises(state.StateError, match="STATE_FILE"):
        state.save(str(blocker / "state.json"), "2026-11")


def test_doctor_passes(env, november, capsys):
    assert main(["doctor"], env) == 0
    out = capsys.readouterr().out
    assert "[FAIL]" not in out
    assert "Playback Reporting plugin: version 19.0.0.0, active" in out
    assert "plays: 3 recorded since 2026-10-01" in out
    assert "[WARN] plugin keeps: 3 months" in out


def test_doctor_says_clearly_when_the_plugin_is_missing(env, fake, capsys):
    fake.plugin = False
    assert main(["doctor"], env) == 1
    out = capsys.readouterr().out
    assert "[FAIL] Playback Reporting plugin: the Playback Reporting plugin is not installed" in out
    fake.plugin, fake.plugin_status, fake.keep_months = True, "Disabled", -1
    assert main(["doctor"], env) == 1
    out = capsys.readouterr().out
    assert "installed but Disabled" in out
    assert "[ ok ] plugin keeps: everything" in out


def test_doctor_fails_on_a_bad_key_and_a_bad_state_folder(env, fake, tmp_path, capsys):
    assert main(["doctor"], {**env, "LOMBO_WRAPPED_JELLYFIN_API_KEY": "wrong"}) == 1
    out = capsys.readouterr().out
    assert "API key accepted: /System/Info: HTTP 401" in out
    assert "plugin keeps: could not read it" in out
    blocker = tmp_path / "file"
    blocker.write_text("")
    assert main(["doctor"], {**env, "LOMBO_WRAPPED_STATE_FILE": str(blocker / "s.json")}) == 1
    assert "[FAIL] state file" in capsys.readouterr().out


def test_bad_settings_exit_2(capsys):
    assert main(["plan"], {}) == 2
    assert "LOMBO_WRAPPED_JELLYFIN_URL" in capsys.readouterr().err


def test_plan_for_a_month_never_posts_or_writes(env, november, capsys):
    assert main(["plan", "--month", "2026-11"], env) == 0
    out = capsys.readouterr().out
    assert "November 2026 on Example" in out
    assert "Watched: 12 h (up 140%)" in out
    assert "Top viewers: Sam 10 h · Alex 2 h" in out
    assert "Due now" not in out
    assert november.posts() == []
    assert not Path(env["LOMBO_WRAPPED_STATE_FILE"]).exists()
    assert main(["plan", "--month", "Nov"], env) == 2


def test_plan_adds_the_year_for_december_and_hides_viewers(env, november, capsys):
    assert main(["plan", "--month", "2026-12"], {**env, "LOMBO_WRAPPED_SHOW_VIEWERS": "false"}) == 0
    out = capsys.readouterr().out
    assert "2026 on Example\nWatched: 17 h" in out
    assert "Top viewers" not in out
    assert "recorded from 2026-10-01 only" in out  # the plugin's data starts in October


def test_plan_says_whether_it_is_due(env, november, capsys):
    assert cli.plan(from_env(env), None, datetime(2026, 12, 1, 11)) == 0
    assert "Due now: yes" in capsys.readouterr().out
    state.save(env["LOMBO_WRAPPED_STATE_FILE"], "2026-11")
    assert cli.plan(from_env(env), None, datetime(2026, 12, 1, 11)) == 0
    assert "Due now: no (2026-11 was already posted)" in capsys.readouterr().out


def test_run_is_quiet_while_dry(env, november, capsys):
    cli.run_once(from_env(env), datetime(2026, 12, 1, 11))
    assert "dry run: nothing posted" in capsys.readouterr().out
    assert november.posts() == []
    assert state.last_posted(env["LOMBO_WRAPPED_STATE_FILE"]) is None
    live_no_hook = {k: v for k, v in env.items() if "WEBHOOK" not in k} | {"LOMBO_WRAPPED_DRY_RUN": "false"}
    cli.run_once(from_env(live_no_hook), datetime(2026, 12, 1, 11))
    assert "no webhook set" in capsys.readouterr().out


def test_run_posts_once_per_month(env, november, capsys):
    cfg = from_env({**env, "LOMBO_WRAPPED_DRY_RUN": "false"})
    cli.run_once(cfg, datetime(2026, 12, 1, 11))
    assert "posted November 2026" in capsys.readouterr().out
    body = november.posts()[0]["body"]
    assert body["embeds"][0]["title"] == "November 2026 on Example"
    cli.run_once(cfg, datetime(2026, 12, 1, 12))
    assert "not due: 2026-11 was already posted" in capsys.readouterr().out
    assert len(november.posts()) == 1
    assert json.loads(Path(env["LOMBO_WRAPPED_STATE_FILE"]).read_text()) == {"last_posted": "2026-11"}


def test_run_posts_month_and_year_in_generic_format(env, november):
    cfg = from_env({**env, "LOMBO_WRAPPED_DRY_RUN": "false", "LOMBO_WRAPPED_WEBHOOK_FORMAT": "generic"})
    cli.run_once(cfg, datetime(2027, 1, 2, 10))
    body = november.posts()[0]["body"]
    assert [p["period"] for p in body["periods"]] == ["2026-12", "2026"]
    assert body["periods"][1]["hours"] == 17
    assert "text" in body


def test_a_failed_post_is_not_recorded_and_is_retried(env, november, capsys):
    november.hook_status = 500
    live = {**env, "LOMBO_WRAPPED_DRY_RUN": "false"}
    with pytest.raises(notify.NotifyError):
        cli.run_once(from_env(live), datetime(2026, 12, 1, 11))
    assert state.last_posted(env["LOMBO_WRAPPED_STATE_FILE"]) is None
    november.hook_status = 204
    cli.run_once(from_env(live), datetime(2026, 12, 1, 12))
    assert state.last_posted(env["LOMBO_WRAPPED_STATE_FILE"]) == "2026-11"


def test_a_post_that_cannot_be_recorded_is_not_sent(env, november, tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("")
    cfg = from_env({**env, "LOMBO_WRAPPED_DRY_RUN": "false", "LOMBO_WRAPPED_STATE_FILE": str(blocker / "s.json")})
    with pytest.raises(state.StateError):
        cli.run_once(cfg, datetime(2026, 12, 1, 11))
    assert november.posts() == []


def test_a_failed_query_posts_nothing(env, november):
    november.plugin = False
    with pytest.raises(JellyfinError):
        cli.run_once(from_env({**env, "LOMBO_WRAPPED_DRY_RUN": "false"}), datetime(2026, 12, 1, 11))
    assert november.posts() == []


def test_main_run_reports_failures(env, fake, capsys):
    fake.plugin = False
    live = {
        **env,
        "LOMBO_WRAPPED_DRY_RUN": "false",
        "LOMBO_WRAPPED_POST_HOUR": "0",
        "LOMBO_WRAPPED_POST_UNTIL_DAY": "28",
    }
    assert main(["run"], live) in (0, 1)  # 0 only when run after day 28 of a month
    assert main(["plan"], env) == 1
    assert "[FAIL]" in capsys.readouterr().err
