"""The General Manager's office brief, built only from stored records: no model call, no new work started.

Python counts and ranks; the manager never approves, retries or starts an outside action. At most three
items that need the user come first, each with its reason, the next step and the task it opens.
"""
from __future__ import annotations

import json
import time

STUCK_AFTER = 30 * 60  # a running task with no new step for 30 minutes counts as stuck
RANK = {"failed": 0, "approval": 1, "question": 2, "stuck": 3}
TEXT = {  # kind -> (reason tr, next tr, reason en, next en)
    "failed": ("Bir adım başarısız oldu; iş bitmedi.", "Görevi aç, hatayı oku, gerekirse yeniden ver.",
               "A step failed; the work is not done.", "Open the task, read the error, give it again if needed."),
    "approval": ("Onayın olmadan hiçbir şey yapılmaz.", "Görevi aç; onayla ya da reddet.",
                 "Nothing happens without your approval.", "Open the task; approve or reject."),
    "question": ("Sekreter senden bilgi bekliyor.", "Görevi aç ve soruyu yanıtla.",
                 "The secretary waits for your answer.", "Open the task and answer the question."),
    "stuck": ("30 dakikadır yeni adım yok.", "Görevi aç; son adıma bak. Ofis işi kendiliğinden yeniden başlatmaz.",
              "No new step for 30 minutes.", "Open the task and check the last step. The office does not restart it."),
}


def _last(m, task_id: int) -> str:
    """The latest specialist step of a task, as its status summary; says so when the record is missing."""
    rows = [s for s in m.steps(task_id) if s["agent"] not in ("secretary", "user", "office") and s["kind"] != "model"]
    if not rows:
        return ""
    s = rows[-1]
    return f"{s['agent']}: {s['kind']} {s['detail'][:140]}"


def brief(m, now: float | None = None, skip: int | None = None) -> dict:
    now = now or time.time()
    tasks = [t for t in m.tasks(200) if t["id"] != skip]  # the status request itself is not open work
    pending = m.approvals("pending")
    items, seen = [], set()

    def add(kind, task_id, title):
        if task_id in seen:
            return
        seen.add(task_id)
        items.append({"kind": kind, "task_id": task_id, "title": (title or "")[:120], "last": _last(m, task_id) if task_id else ""})

    for t in tasks:
        if t["status"] in ("failed", "partial", "error"):
            add("failed", t["id"], t["text"])
    for a in pending:
        add("approval", a["task_id"], f"{a['tool']} ({a['agent']})")
    for t in tasks:
        if t["status"] in ("needs_info", "needs_confirmation"):
            add("question", t["id"], t["text"])
    for t in tasks:
        if t["status"] == "running":
            steps = m.steps(t["id"])
            if now - (steps[-1]["ts"] if steps else t["created"]) > STUCK_AFTER:
                add("stuck", t["id"], t["text"])
    items.sort(key=lambda i: RANK[i["kind"]])
    ready = []
    for s in m.recent_steps(300):
        if s["kind"] == "output" and s["task_id"] not in {r["task_id"] for r in ready}:
            try:
                o = json.loads(s["detail"])
            except ValueError:
                continue
            ready.append({"task_id": s["task_id"], "agent": s["agent"], "title": o.get("subject") or o.get("path") or o.get("type", "output")})
    counts = {"open": sum(t["status"] == "running" for t in tasks), "approvals": len(pending),
              "failed": sum(i["kind"] == "failed" for i in items), "ready": len(ready),
              "needs_you": len(items)}
    return {"counts": counts, "top": items[:3], "more": max(0, len(items) - 3), "ready": ready[:5], "ts": now}


def render(b: dict, tr: bool) -> str:
    c = b["counts"]
    head = (f"Ofis durumu: {c['open']} açık iş, {c['approvals']} bekleyen onay, {c['failed']} hata, {c['ready']} hazır çıktı."
            if tr else f"Office status: {c['open']} open, {c['approvals']} waiting approval, {c['failed']} failed, {c['ready']} ready.")
    lines = [head]
    if not b["top"]:
        lines.append("Müdahale gereken iş yok." if tr else "Nothing needs you right now.")
    for i, it in enumerate(b["top"], 1):
        why, nxt = TEXT[it["kind"]][0:2] if tr else TEXT[it["kind"]][2:4]
        last = it["last"] or ("son durum kaydı yok (eksik bilgi)" if tr else "no status record (information missing)")
        lines.append(f"{i}. #{it['task_id']} {it['title']}\n   {'Neden' if tr else 'Why'}: {why} "
                     f"{'Son durum' if tr else 'Last'}: {last}\n   {'Sonraki adım' if tr else 'Next'}: {nxt}")
    if b["more"]:
        lines.append(f"+{b['more']} iş daha Today ekranında." if tr else f"+{b['more']} more on the Today screen.")
    if b["ready"]:
        lines.append(("Hazır: " if tr else "Ready: ") + ", ".join(f"#{r['task_id']} {r['title']}" for r in b["ready"][:3]))
    return "\n".join(lines)
