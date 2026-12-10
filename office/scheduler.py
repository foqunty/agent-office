"""Proactive behaviour: cron triggers ("0 */3 * * *") and simple events (new mail, new trend file)."""
from __future__ import annotations

import datetime as dt
import threading
import time
from pathlib import Path

from .config import ROOT


def _field_match(expr: str, value: int, lo: int, hi: int) -> bool:
    for part in expr.split(","):
        step = 1
        if "/" in part:
            part, s = part.split("/")
            step = int(s)
        if part in ("*", ""):
            start, end = lo, hi
        elif "-" in part:
            start, end = map(int, part.split("-"))
        else:
            start = end = int(part)
        if start <= value <= end and (value - start) % step == 0:
            return True
    return False


def cron_match(expr: str, when: dt.datetime) -> bool:
    minute, hour, dom, month, dow = expr.split()
    return (_field_match(minute, when.minute, 0, 59) and _field_match(hour, when.hour, 0, 23)
            and _field_match(dom, when.day, 1, 31) and _field_match(month, when.month, 1, 12)
            and _field_match(dow, (when.weekday() + 1) % 7, 0, 6))


def _event_fingerprint(event: str) -> str:
    folders = {"new_mail": ROOT / "data" / "demo" / "inbox", "new_trend": ROOT / "data" / "trends",
               "new_whatsapp": ROOT / "data" / "whatsapp",
               "new_task_pdf": Path.home() / "Downloads"}
    folder = folders.get(event)
    if not folder or not folder.exists():
        return ""
    pattern = "NEXA_Week_*_Tasks.pdf" if event == "new_task_pdf" else "*"
    return "|".join(sorted(f.name for f in folder.glob(pattern)))


def due_triggers(office, now: dt.datetime | None = None) -> list[tuple[str, dict]]:
    now = (now or dt.datetime.now()).replace(second=0, microsecond=0)
    due = []
    for agent in office.workers():
        for i, trig in enumerate(agent.triggers or []):
            if isinstance(trig, str):  # "cron: 0 8 * * *" | "event: new_mail" (PDF format)
                kind, _, value = trig.partition(":")
                trig = {kind.strip(): value.strip(), "task": "Run your scheduled routine for this trigger."}
            key = f"{agent.name}:{i}"
            if "cron" in trig and cron_match(trig["cron"], now):
                if office.memory.last_run(key) < now.timestamp():
                    due.append((key, {"agent": agent.name, **trig, "_ts": now.timestamp()}))
            elif "event" in trig:
                fp = _event_fingerprint(trig["event"])
                prev = office.memory._all("SELECT value FROM prefs WHERE key=?", (f"__event:{key}",))
                if fp and (not prev or prev[0]["value"] != fp):
                    office.memory.set_pref(f"__event:{key}", fp)
                    if prev:  # first sighting only records the baseline
                        due.append((key, {"agent": agent.name, **trig, "_ts": time.time()}))
    return due


MEETING_MINUTES = 15  # how long attendees stay in the meeting room on the live map


def run_jobs(office, now: dt.datetime | None = None) -> list[str]:
    """User-scheduled tasks and meetings from the panel. A task goes through the secretary, so the
    risky guard and approvals still apply; a meeting stores the user's note as a team preference."""
    now = now or dt.datetime.now()
    mem, ran = office.memory, []
    for job in mem.due_jobs(now.isoformat(timespec="minutes")):
        if job["status"] != "scheduled":
            continue
        try:
            at = dt.datetime.fromisoformat(job["at"])
        except ValueError:  # a broken row is marked failed and never stops the other jobs
            mem.update_job(job["id"], status="failed", last_status="failed", result=f"invalid date {job['at']!r}")
            ran.append(f"job #{job['id']}: invalid date")
            continue
        if at > now:
            continue
        nxt = None
        if job["repeat"] in ("daily", "weekly"):  # next run after now, so a missed day does not fire twice
            nxt, step = at, dt.timedelta(days=1 if job["repeat"] == "daily" else 7)
            while nxt <= now:
                nxt += step
        if not mem.claim_job(job["id"], job["at"], nxt.isoformat(timespec="minutes") if nxt else None):
            continue  # another tick took it
        if job["kind"] == "meeting":
            who = ", ".join(job["attendees"])
            mem.set_pref(f"meeting #{job['id']} note for {who}", job["text"], "agents:" + ",".join(job["attendees"]))
            mem.step(None, "general_manager", "meeting", f"meeting #{job['id']} with {who}: {job['text']}")
            mem.update_job(job["id"], last_status="done", result=f"note shared with {who}", **({} if nxt else {"status": "done"}))
            ran.append(f"meeting #{job['id']}")
            continue
        try:
            ans = office.ask(job["text"], source="schedule")
            ok = ans.status not in ("error", "failed")
            mem.update_job(job["id"], last_status=ans.status, result=f"task #{ans.task_id}: {ans.text[:300]}",
                           **({} if nxt else {"status": "done" if ok else "failed"}))
            ran.append(f"task #{job['id']}: {ans.status}")
        except Exception as exc:  # noqa: BLE001
            mem.update_job(job["id"], last_status="failed", result=f"error: {exc}"[:300], **({} if nxt else {"status": "failed"}))
            ran.append(f"task #{job['id']}: error {exc}")
    return ran


def due_reminders(office, now: dt.datetime | None = None) -> list[str]:
    """Deliver each due reminder once: claimed in SQLite, then shown as a 'reminder' step in the panel."""
    now, out = now or dt.datetime.now(), []
    for r in office.memory.reminders():
        try:
            due = dt.datetime.fromisoformat(r["due"])
        except ValueError:
            due = None
        if due and due > now:
            continue
        if office.memory.claim_reminder(r["id"]):
            text = r["text"] if due else f"{r['text']} (invalid due date {r['due']!r})"
            office.memory.step(None, "time_manager", "reminder", text)
            out.append(f"reminder #{r['id']}")
    return out


def tick(office, now: dt.datetime | None = None) -> list[str]:
    ran = run_jobs(office, now) + due_reminders(office, now)
    for key, trig in due_triggers(office, now):
        office.memory.mark_run(key, trig["_ts"] + 1)
        try:
            text = office.run_agent(trig["agent"], trig.get("task", "Run your scheduled routine."), source="trigger")
            ran.append(f"{trig['agent']}: {text[:120]}")
        except Exception as exc:  # noqa: BLE001
            ran.append(f"{trig['agent']}: error {exc}")
    return ran


def start_background(office, interval: int = 30) -> threading.Thread:
    def loop():
        while True:
            try:
                tick(office)
            except Exception as exc:  # noqa: BLE001  one bad tick must not stop the scheduler thread
                office.memory.step(None, "secretary", "error", f"scheduler tick failed: {exc}"[:500])
            time.sleep(interval)
    t = threading.Thread(target=loop, daemon=True, name="office-scheduler")
    t.start()
    return t
