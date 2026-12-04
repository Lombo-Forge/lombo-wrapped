"""The decisions. Pure: no network, no disk, no clock, so tests need no fakes.

Which periods are due, the numbers for one period, and the messages that carry them.
The summary document and the message bodies are described in docs/architecture.md.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
EMBED_COLOUR = 0xFF6A1A
# Playback Reporting stores an episode as "Series - s01e02 - Episode name".
_EPISODE = re.compile(r"^(.*?) - s\d+e\d+ - ", re.IGNORECASE)


@dataclass(frozen=True)
class Play:
    user_id: str
    item_type: str
    item_name: str
    day: date
    seconds: float


@dataclass(frozen=True)
class Period:
    key: str  # "2026-11" or "2026"
    label: str  # "November 2026" or "2026"
    start: date
    end: date  # exclusive
    prev_start: date
    prev_end: date  # exclusive


def title_key(item_type: str, item_name: str) -> str:
    """An episode counts as its show; anything else keeps its name."""
    name = item_name or "Unknown"
    if item_type == "Episode":
        m = _EPISODE.match(name)
        if m and m.group(1):
            return m.group(1)
    return name


def month_start(d: date, back: int = 0) -> date:
    """First day of the month `back` months before d's month."""
    n = d.year * 12 + d.month - 1 - back
    return date(n // 12, n % 12 + 1, 1)


def parse_month(text: str) -> date:
    """'2026-11' -> date(2026, 11, 1). ValueError for anything else."""
    if not re.fullmatch(r"\d{4}-\d{2}", text.strip()):
        raise ValueError(f"month must look like 2026-11 (got {text!r})")
    return date.fromisoformat(text.strip() + "-01")


def trend_pct(cur_seconds: float, prev_seconds: float) -> int | None:
    """Percent change against the period before, or None when there is under an hour to compare with."""
    if prev_seconds < 3600:
        return None
    return round((cur_seconds - prev_seconds) / prev_seconds * 100)


def periods(month: date) -> list[Period]:
    """The month to sum up, and the whole year as well when it is December."""
    m = month_start(month)
    out = [Period(m.strftime("%Y-%m"), m.strftime("%B %Y"), m, month_start(m, -1), month_start(m, 1), m)]
    if m.month == 12:
        y = m.year
        out.append(Period(str(y), str(y), date(y, 1, 1), date(y + 1, 1, 1), date(y - 1, 1, 1), date(y, 1, 1)))
    return out


def due(now: datetime, post_hour: int, until_day: int, last_posted: str | None) -> tuple[bool, str]:
    """(True, "2026-11") when last month's post should go out now, else (False, why)."""
    key = month_start(now.date(), 1).strftime("%Y-%m")
    if last_posted == key:
        return False, f"{key} was already posted"
    if now.day > until_day:
        return False, f"it is past day {until_day} of the month, so {key} is skipped"
    if now.hour < post_hour:
        return False, f"posts from {post_hour:02d}:00"
    return True, key


def summarize(
    period: Period,
    plays: list[Play],
    prev_seconds: float,
    names: dict[str, str],
    data_since: date | None,
    show_viewers: bool = True,
    top: int = 3,
) -> dict[str, Any]:
    """The numbers for one period (docs/architecture.md, "The summary document")."""
    plays = [p for p in plays if period.start <= p.day < period.end and p.seconds > 0]
    total = sum(p.seconds for p in plays)
    per_user: dict[str, float] = {}
    per_day: dict[int, float] = {}
    per_title: dict[str, float] = {}
    who: dict[str, set[str]] = {}
    for p in plays:
        per_user[p.user_id] = per_user.get(p.user_id, 0.0) + p.seconds
        per_day[p.day.weekday()] = per_day.get(p.day.weekday(), 0.0) + p.seconds
        t = title_key(p.item_type, p.item_name)
        per_title[t] = per_title.get(t, 0.0) + p.seconds
        who.setdefault(t, set()).add(p.user_id)
    ranked = sorted(per_title.items(), key=lambda kv: (-kv[1], kv[0]))
    titles = [
        {"title": t, "hours": round(s / 3600, 1), "people": len(who[t])} for t, s in ranked if round(s / 3600, 1) > 0
    ]
    viewers = sorted(per_user.items(), key=lambda kv: (-kv[1], kv[0]))[:top] if show_viewers else []
    comparable = data_since is None or data_since <= period.prev_start
    return {
        "period": period.key,
        "label": period.label,
        "start": period.start.isoformat(),
        "end": period.end.isoformat(),
        "hours": round(total / 3600),
        "change_pct": trend_pct(total, prev_seconds) if comparable else None,
        "people": len(per_user),
        "busiest_day": WEEKDAYS[max(per_day, key=lambda d: per_day[d])] if per_day else None,
        "titles": titles[:top],
        "viewers": [{"name": names.get(u, "Someone"), "hours": round(s / 3600)} for u, s in viewers if s >= 1800],
        "data_since": data_since.isoformat() if data_since and data_since > period.start else None,
    }


def _watched(s: dict[str, Any]) -> str:
    ch = s["change_pct"]
    return f"{s['hours']} h" + (f" ({'up' if ch >= 0 else 'down'} {abs(ch)}%)" if ch is not None else "")


def _titles(s: dict[str, Any]) -> list[str]:
    return [
        f"{i}. {t['title'][:100]} · {t['hours']} h ({t['people']} {'person' if t['people'] == 1 else 'people'})"
        for i, t in enumerate(s["titles"], 1)
    ]


def _viewers(s: dict[str, Any]) -> str:
    return " · ".join(f"{v['name']} {v['hours']} h" for v in s["viewers"])


def _since(s: dict[str, Any]) -> str:
    return f"Plays are recorded from {s['data_since']} only." if s["data_since"] else ""


def text(s: dict[str, Any], server: str) -> str:
    lines = [
        f"{s['label']} on {server}",
        f"Watched: {_watched(s)}",
        f"People: {s['people']}",
        f"Busiest day: {s['busiest_day'] or 'none'}",
    ]
    if s["titles"]:
        lines += ["Most watched:", *("  " + t for t in _titles(s))]
    if s["viewers"]:
        lines.append(f"Top viewers: {_viewers(s)}")
    if s["data_since"]:
        lines.append(_since(s))
    return "\n".join(lines)


def _embed(s: dict[str, Any], server: str) -> dict[str, Any]:
    fields: list[dict[str, Any]] = [
        {"name": "Watched", "value": f"**{_watched(s)}**", "inline": True},
        {"name": "People", "value": f"**{s['people']}**", "inline": True},
        {"name": "Busiest day", "value": f"**{s['busiest_day'] or 'none'}**", "inline": True},
    ]
    if s["titles"]:
        fields.append({"name": "Most watched", "value": "\n".join(_titles(s)), "inline": False})
    if s["viewers"]:
        fields.append({"name": "Top viewers", "value": _viewers(s), "inline": False})
    embed: dict[str, Any] = {"title": f"{s['label']} on {server}"[:256], "color": EMBED_COLOUR, "fields": fields}
    if s["data_since"]:
        embed["footer"] = {"text": _since(s)}
    return embed


def discord_body(summaries: list[dict[str, Any]], server: str) -> dict[str, Any]:
    return {"content": f"**{server} wrapped**", "embeds": [_embed(s, server) for s in summaries]}


def generic_body(summaries: list[dict[str, Any]], server: str) -> dict[str, Any]:
    return {
        "version": 1,
        "server": server,
        "text": "\n\n".join(text(s, server) for s in summaries),
        "periods": summaries,
    }
