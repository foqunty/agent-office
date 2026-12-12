"""Calendar from an .ics file (CALENDAR_ICS or the synthetic demo calendar). Minimal ICS parser."""
from __future__ import annotations

import datetime as dt
import os
from pathlib import Path
from zoneinfo import ZoneInfo

from ..config import OUT_DIR, ROOT
from . import S, tool

DEMO_ICS = ROOT / "data" / "demo" / "calendar.ics"
ADDITIONS = OUT_DIR / "calendar_additions.ics"


def _ics_path() -> Path:
    if os.environ.get("CALENDAR_ICS"):
        return Path(os.environ["CALENDAR_ICS"]).expanduser()
    if any(os.environ.get(k) == "1" for k in ("OFFICE_DEMO", "OFFICE_MOCK", "OFFICE_PUBLIC_DEMO")):
        return DEMO_ICS
    # a real office never shows the synthetic calendar as if it were the user's own
    raise RuntimeError("no calendar connected: export your calendar as .ics and set CALENDAR_ICS in .env")


def _local_tz():
    name = os.environ.get("OFFICE_TZ")
    return ZoneInfo(name) if name else dt.datetime.now().astimezone().tzinfo


def _parse_dt(value: str, params: str = "") -> dt.datetime:
    """ICS time -> naive local wall-clock time. UTC ('Z') and TZID times are converted, floating times kept."""
    value = value.strip()
    if "T" not in value:
        return dt.datetime.strptime(value, "%Y%m%d")  # all-day: local midnight
    naive = dt.datetime.strptime(value.rstrip("Z"), "%Y%m%dT%H%M%S")
    tzid = next((p[5:] for p in params.split(";") if p.startswith("TZID=")), None)
    src = dt.timezone.utc if value.endswith("Z") else ZoneInfo(tzid) if tzid else None
    return naive.replace(tzinfo=src).astimezone(_local_tz()).replace(tzinfo=None) if src else naive


def events() -> list[dict]:
    out, cur = [], None
    files = [_ics_path()] + ([ADDITIONS] if ADDITIONS.exists() else [])
    for f in files:
        if not f.exists():
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.startswith("BEGIN:VEVENT"):
                cur = {}
            elif line.startswith("END:VEVENT") and cur is not None:
                out.append(cur)
                cur = None
            elif cur is not None and ":" in line:
                key, _, val = line.partition(":")
                key, _, params = key.partition(";")
                if key in ("DTSTART", "DTEND"):
                    cur[key.lower()] = _parse_dt(val, params)
                elif key in ("SUMMARY", "DESCRIPTION", "LOCATION", "ATTENDEE"):
                    cur.setdefault(key.lower(), "")
                    cur[key.lower()] = (cur[key.lower()] + " " + val).strip()
    return sorted(out, key=lambda e: e.get("dtstart", dt.datetime.min))


def _fmt(e: dict) -> dict:
    return {"start": e["dtstart"].strftime("%Y-%m-%d %H:%M"), "end": e.get("dtend", e["dtstart"]).strftime("%H:%M"),
            "title": e.get("summary", ""), "attendees": e.get("attendee", ""), "notes": e.get("description", "")}


@tool("cal_events", "List calendar events between two dates (YYYY-MM-DD).",
      {"start": S("from date"), "end": S("to date")}, ["start", "end"])
def cal_events(ctx, start: str, end: str):
    a = dt.datetime.fromisoformat(start)
    b = dt.datetime.fromisoformat(end) + dt.timedelta(days=1)
    return [_fmt(e) for e in events() if e["dtstart"] < b and e.get("dtend", e["dtstart"]) >= a] or "no events"


@tool("cal_free_slots", "Free slots on a day between 09:00 and 22:00 of at least N minutes.",
      {"date": S("YYYY-MM-DD"), "min_minutes": S("minimum length", "integer")}, ["date"])
def cal_free_slots(ctx, date: str, min_minutes: int = 45):
    day = dt.datetime.fromisoformat(date)
    cursor, end_of_day = day.replace(hour=9), day.replace(hour=22)
    # every event that overlaps the window counts, including ones that start the night before or last all day
    busy = sorted((max(e["dtstart"], cursor), min(e.get("dtend", e["dtstart"]), end_of_day)) for e in events()
                  if e["dtstart"] < end_of_day and e.get("dtend", e["dtstart"]) > cursor)
    free = []
    for s, e in busy + [(end_of_day, end_of_day)]:
        if (s - cursor).total_seconds() >= min_minutes * 60:
            free.append(f"{cursor:%H:%M}-{s:%H:%M}")
        cursor = max(cursor, e)
    return free or "no free slot"


@tool("cal_conflicts", "Find overlapping events in the next N days (from today, or from start: YYYY-MM-DD).",
      {"days": S("days ahead", "integer"), "start": S("first day, default today")})
def cal_conflicts(ctx, days: int = 7, start: str = ""):
    now = dt.datetime.fromisoformat(start) if start else dt.datetime.now()
    evs = [e for e in events() if now <= e["dtstart"] <= now + dt.timedelta(days=days)]
    clashes = []
    for i, a in enumerate(evs):
        for b in evs[i + 1:]:
            if b["dtstart"] < a.get("dtend", a["dtstart"]):
                clashes.append({"a": _fmt(a), "b": _fmt(b)})
    return clashes or "no conflicts"


@tool("cal_add_block", "Add a calendar block. Changes the calendar → requires human approval.",
      {"start": S("ISO start, e.g. 2026-12-08T14:00"), "minutes": S("length", "integer"), "title": S("title")},
      ["start", "minutes", "title"], irreversible=True)
def cal_add_block(ctx, start: str, minutes: int, title: str):
    s = dt.datetime.fromisoformat(start)
    e = s + dt.timedelta(minutes=int(minutes))
    ADDITIONS.parent.mkdir(parents=True, exist_ok=True)
    block = (f"BEGIN:VEVENT\nDTSTART:{s:%Y%m%dT%H%M%S}\nDTEND:{e:%Y%m%dT%H%M%S}\n"
             f"SUMMARY:{title}\nDESCRIPTION:added by {ctx.agent}\nEND:VEVENT\n")
    with ADDITIONS.open("a", encoding="utf-8") as f:
        f.write(block)
    return f"added {title} {s:%Y-%m-%d %H:%M}-{e:%H:%M}"
