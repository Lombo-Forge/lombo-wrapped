from datetime import date, datetime

import pytest

from lombo_wrapped import core
from lombo_wrapped.core import Play

NOV = core.periods(date(2026, 11, 1))[0]


def _plays():
    return [
        Play("a", "Episode", "Example Show - s01e01 - Pilot", date(2026, 11, 3), 36000),  # a Tuesday
        Play("b", "Movie", "Example Movie", date(2026, 11, 4), 7200),
    ]


def test_title_key_groups_a_show_but_not_a_movie():
    assert core.title_key("Episode", "Example Show - s01e09 - Pilot") == "Example Show"
    assert core.title_key("Episode", "A - B - S01E02 - C") == "A - B"  # a dash in the show's name
    assert core.title_key("Movie", "Heat - s01e01 - not an episode") == "Heat - s01e01 - not an episode"
    assert core.title_key("Episode", "Odd name") == "Odd name"
    assert core.title_key("Movie", "") == "Unknown"


def test_month_start_goes_back_across_years():
    assert core.month_start(date(2026, 1, 15), 1) == date(2025, 12, 1)
    assert core.month_start(date(2026, 12, 31), -1) == date(2027, 1, 1)


def test_parse_month():
    assert core.parse_month("2026-11") == date(2026, 11, 1)
    for bad in ("2026-13", "26-11", "November", "2026-11-01"):
        with pytest.raises(ValueError, match=r"month|2026"):
            core.parse_month(bad)


def test_trend_pct_hides_what_would_mislead():
    assert core.trend_pct(7200, 3600) == 100
    assert core.trend_pct(1800, 3600) == -50
    assert core.trend_pct(7200, 600) is None  # nothing real to compare with


def test_the_year_is_added_after_december():
    assert [p.label for p in core.periods(date(2026, 12, 1))] == ["December 2026", "2026"]
    assert [p.label for p in core.periods(date(2026, 11, 20))] == ["November 2026"]
    year = core.periods(date(2026, 12, 1))[1]
    assert (year.start, year.end, year.prev_start, year.prev_end) == (
        date(2026, 1, 1),
        date(2027, 1, 1),
        date(2025, 1, 1),
        date(2026, 1, 1),
    )
    assert (NOV.prev_start, NOV.prev_end, NOV.end) == (date(2026, 10, 1), date(2026, 11, 1), date(2026, 12, 1))


@pytest.mark.parametrize(
    ("now", "last", "expected"),
    [
        (datetime(2026, 12, 1, 10), None, (True, "2026-11")),
        (datetime(2026, 12, 1, 9), None, (False, "posts from 10:00")),
        (datetime(2026, 12, 3, 23), None, (True, "2026-11")),  # missed the 1st: still sent
        (datetime(2026, 12, 1, 12), "2026-11", (False, "2026-11 was already posted")),
        (datetime(2026, 12, 8, 12), None, (False, "it is past day 7 of the month, so 2026-11 is skipped")),
        (datetime(2027, 1, 1, 10), "2026-11", (True, "2026-12")),
    ],
)
def test_due(now, last, expected):
    assert core.due(now, 10, 7, last) == expected


def test_summary_numbers_and_viewer_privacy():
    s = core.summarize(NOV, _plays(), 18000, {"a": "Sam", "b": "Alex"}, date(2026, 1, 1))
    assert (s["hours"], s["people"], s["change_pct"], s["busiest_day"]) == (12, 2, 140, "Tuesday")
    assert s["viewers"][0] == {"name": "Sam", "hours": 10}
    assert s["titles"][0] == {"title": "Example Show", "hours": 10.0, "people": 1}
    assert s["data_since"] is None
    assert core.summarize(NOV, _plays(), 18000, {}, None, show_viewers=False)["viewers"] == []
    assert core.summarize(NOV, _plays(), 0, {}, None)["viewers"][1]["name"] == "Someone"  # a deleted user


def test_a_show_counts_once_and_tiny_titles_are_left_out():
    plays = [
        Play("a", "Episode", "Show - s01e01 - One", date(2026, 11, 5), 3600),
        Play("b", "Episode", "Show - s01e02 - Two", date(2026, 11, 6), 3600),
        Play("a", "TvChannel", "Some channel", date(2026, 11, 6), 120),  # 2 minutes: "0.0 h"
    ]
    s = core.summarize(NOV, plays, 0, {}, None)
    assert s["titles"] == [{"title": "Show", "hours": 2.0, "people": 2}]


def test_plays_outside_the_period_or_empty_do_not_count():
    plays = [
        *_plays(),
        Play("c", "Movie", "X", date(2026, 12, 1), 99999),
        Play("d", "Movie", "Y", date(2026, 11, 9), 0),
    ]
    s = core.summarize(NOV, plays, 0, {}, None)
    assert (s["people"], s["hours"]) == (2, 12)


def test_an_empty_month():
    s = core.summarize(NOV, [], 0, {}, None)
    assert (s["hours"], s["people"], s["busiest_day"], s["titles"], s["change_pct"]) == (0, 0, None, [], None)
    assert "Busiest day: none" in core.text(s, "Example")


def test_partly_recorded_data_is_said_and_not_compared():
    s = core.summarize(NOV, _plays(), 18000, {}, date(2026, 10, 15))
    assert s["change_pct"] is None  # October was only half recorded
    assert s["data_since"] is None  # November itself is whole
    s = core.summarize(NOV, _plays(), 18000, {}, date(2026, 11, 2))
    assert s["data_since"] == "2026-11-02"
    assert "recorded from 2026-11-02 only" in core.text(s, "Example")
    assert "recorded from" in core.discord_body([s], "Example")["embeds"][0]["footer"]["text"]


def test_discord_body():
    s = core.summarize(NOV, _plays(), 18000, {"a": "Sam"}, None)
    body = core.discord_body([s], "Example")
    embed = body["embeds"][0]
    assert body["content"] == "**Example wrapped**"
    assert embed["title"] == "November 2026 on Example"
    assert [f["name"] for f in embed["fields"]] == ["Watched", "People", "Busiest day", "Most watched", "Top viewers"]
    assert embed["fields"][0]["value"] == "**12 h (up 140%)**"
    assert "1. Example Show · 10.0 h (1 person)" in embed["fields"][3]["value"]
    hidden = core.summarize(NOV, _plays(), 18000, {}, None, show_viewers=False)
    assert "Top viewers" not in [f["name"] for f in core.discord_body([hidden], "Example")["embeds"][0]["fields"]]


def test_generic_body_has_numbers_and_text():
    sums = [core.summarize(p, _plays(), 0, {}, None) for p in core.periods(date(2026, 12, 1))]
    body = core.generic_body(sums, "Example")
    assert body["version"] == 1
    assert body["server"] == "Example"
    assert [p["period"] for p in body["periods"]] == ["2026-12", "2026"]
    assert body["periods"][1]["hours"] == 12
    assert "December 2026 on Example" in body["text"]
    assert "2026 on Example" in body["text"]
    assert "Watched: 12 h\n" in body["text"]  # no change shown without an hour to compare with


def test_a_viewer_under_half_an_hour_is_left_out():
    plays = [Play("a", "Movie", "X", date(2026, 11, 5), 7200), Play("b", "Movie", "X", date(2026, 11, 5), 600)]
    assert [v["name"] for v in core.summarize(NOV, plays, 0, {"a": "Sam", "b": "Alex"}, None)["viewers"]] == ["Sam"]
