"""Time manager's own tools: deadline countdown against real free calendar time."""
import datetime as dt

from office.tools import S, tool


@tool("deadline_countdown", "Hours left until a deadline, free calendar hours (09-22) until then, and whether the work fits.",
      {"deadline": S("ISO date-time, e.g. 2026-12-11T18:00"), "hours_needed": S("estimated work hours", "number")},
      ["deadline"])
def deadline_countdown(ctx, deadline: str, hours_needed: float = 0):
    from office.tools.calendar import events
    now, end = dt.datetime.now(), dt.datetime.fromisoformat(deadline)
    free = 0.0
    day = now.replace(minute=0, second=0, microsecond=0)
    while day.date() <= end.date():
        start = max(day.replace(hour=9), now) if day.date() == now.date() else day.replace(hour=9)
        stop = min(day.replace(hour=22), end)
        if stop > start:
            spans = sorted((max(e["dtstart"], start), min(e.get("dtend", e["dtstart"]), stop)) for e in events()
                           if e["dtstart"] < stop and e.get("dtend", e["dtstart"]) > start)
            busy, cur = 0.0, start  # merge overlapping meetings so shared time is counted once
            for s, e in spans:
                if e > cur:
                    busy += (e - max(s, cur)).total_seconds()
                    cur = e
            free += max(0, (stop - start).total_seconds() - busy) / 3600
        day = (day + dt.timedelta(days=1)).replace(hour=0)
    left = (end - now).total_seconds() / 3600
    return {"hours_left": round(left, 1), "free_calendar_hours": round(free, 1), "hours_needed": hours_needed,
            "fits": free >= hours_needed if hours_needed else None,
            "warning": f"only {free:.1f} free hours for {hours_needed}h of work" if hours_needed and free < hours_needed else ""}
