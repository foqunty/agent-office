"""Local web panel (stdlib only), bound to 127.0.0.1. Task flow, agent traces, approvals, cost."""
from __future__ import annotations

import datetime as dt
import json
import time
import os
import urllib.parse
import re
import secrets
import threading
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import delivery
from .config import OUT_DIR, ROOT
from .tools.ledger import budget_snapshot

UI = ROOT / "ui" / "index.html"
AT = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")
CHAT_TO = {"secretary", "general_manager"}

# Public demo: every visitor gets an own in-memory office seeded with the synthetic data, so nobody sees or changes
# another visitor's tasks, approvals or jobs. Sessions end after an hour idle; the oldest go first past the cap.
SESSION_TTL, SESSION_CAP, RATE_N, RATE_WINDOW = 3600, 300, 20, 600
SESSIONS: dict[str, list] = {}  # sid -> [last_used, office]
RUNS: dict[str, deque] = {}  # client ip -> times of model runs (tasks, chat, retries, replays)
LOCK = threading.Lock()


def visitor_office(base, sid: str | None):
    """(office, new_sid or None). Outside the public demo the one real office."""
    if not PUBLIC_HOST:
        return base, None
    from .core import Office
    from .demo import seed
    from .memory import Memory
    now = time.time()
    with LOCK:
        for k in [k for k, v in SESSIONS.items() if now - v[0] > SESSION_TTL]:
            del SESSIONS[k]
        if sid in SESSIONS:
            SESSIONS[sid][0] = now
            return SESSIONS[sid][1], None
        while len(SESSIONS) >= SESSION_CAP:
            del SESSIONS[min(SESSIONS, key=lambda k: SESSIONS[k][0])]
        mem = Memory(":memory:")
        seed(mem)
        sid = secrets.token_urlsafe(24)
        SESSIONS[sid] = [now, Office(memory=mem, cfg=base.cfg, mock=True)]
        return SESSIONS[sid][1], sid


def rate_ok(ip: str) -> bool:
    now = time.time()
    with LOCK:
        q = RUNS.setdefault(ip, deque())
        while q and now - q[0] > RATE_WINDOW:
            q.popleft()
        if len(q) >= RATE_N:
            return False
        q.append(now)
        if len(RUNS) > 5000:  # forget idle addresses
            for k in [k for k, v in RUNS.items() if not v or now - v[-1] > RATE_WINDOW]:
                del RUNS[k]
        return True


def agent_rows(office) -> list[dict]:
    status = {r["agent"]: r for r in office.model_status()}
    return [{"name": a.name, "title": a.title, "department": a.department, "model": a.model,
             "active": status.get(a.name, {}).get("active"), "enabled": a.enabled,
             "reports_to": a.reports_to, "role": a.role} for a in office.cfg.agents.values()]


def welcome_wall(office) -> list[dict]:
    """Agents that joined after the first start get a poster. The team present at the first start is
    stored quietly as known, so the wall only shows real newcomers (a new folder under agents/)."""
    m, names = office.memory, list(office.cfg.agents)
    known = m.marks("known:")
    for n in names:
        if n not in known:
            m.mark_run("known:" + n, 0.0 if not known else None)
            if known:
                m.mark_run("welcome:" + n)
    return [{"name": n, "ts": ts} for n, ts in sorted(m.marks("welcome:").items(), key=lambda kv: kv[1])
            if n in office.cfg.agents]


def new_job(office, body: dict) -> tuple[int, dict]:
    kind, at, text = body.get("kind"), str(body.get("at") or ""), str(body.get("text") or "").strip()
    repeat = body.get("repeat") or ""
    attendees = body.get("attendees") or []
    if kind not in ("task", "meeting") or not AT.match(at) or not text or len(text) > 1000 or repeat not in ("", "daily", "weekly"):
        return 400, {"error": "need kind task|meeting, at YYYY-MM-DDTHH:MM, text (1-1000 chars), repeat ''|daily|weekly"}
    try:
        dt.datetime.fromisoformat(at)  # the regex lets 2026-02-30 through
    except ValueError:
        return 400, {"error": f"{at} is not a real date and time"}
    if kind == "meeting":
        if not isinstance(attendees, list) or not attendees or not set(attendees) <= set(office.cfg.agents):
            return 400, {"error": "attendees must be a non-empty list of known agents"}
        repeat = ""
    else:
        attendees = []
    return 200, {"id": office.memory.add_job(kind, at, text, repeat, attendees)}


def today(m) -> dict:
    """The 'Today' lists, built only from stored records (no model call). A task shows once, in the list
    that needs you most: decision > follow up > ready to open."""
    now, day = time.time(), 86400
    tasks = {t["id"]: t for t in m.tasks(200)}
    out, used = {"decide": [], "follow": [], "ready": []}, set()

    def add(lst, task_id, title, why, action, ref=None, **extra):
        if task_id and task_id in used:
            return
        if task_id:
            used.add(task_id)
        out[lst].append({"task_id": task_id, "title": title[:120], "why": why, "action": action, "ref": ref, **extra})

    for a in m.approvals("pending"):
        add("decide", a["task_id"], f"{a['tool']} by {a['agent']}",
            "Waits for your approval: nothing happens until you decide.", "Review and approve", a["id"])
    for t in tasks.values():
        if t["status"] in ("needs_info", "needs_confirmation") and now - t["created"] < 7 * day:
            add("decide", t["id"], t["text"], "The secretary asked you a question.", "Answer")
    for t in tasks.values():
        if t["status"] in ("partial", "failed", "error") and now - t["created"] < 3 * day:
            add("follow", t["id"], t["text"], "A step failed or could not be checked.", "Open and retry")
    for j in m.jobs(200):
        if j["last_status"] == "failed":
            add("follow", None, j["text"], f"Scheduled run failed: {(j['result'] or '')[:80]}", "Check the auto task", j["id"])
    steps = m.recent_steps(300)
    for s in steps:
        if s["kind"] == "reminder" and now - s["ts"] < day:
            add("follow", None, s["detail"], "A reminder is due.", "Mark as seen", s["id"])
    outs = [s for s in steps if s["kind"] == "output" and now - s["ts"] < 3 * day]
    deliv = {s["task_id"]: delivery.state(m.steps(s["task_id"])) for s in outs if s["task_id"]}
    for s in outs:  # a delivery that failed or is unknown needs a person, before anything counts as ready
        if (d := deliv.get(s["task_id"])) and d["state"] == "check":
            add("follow", s["task_id"], m.task(s["task_id"])["text"], d["reason"], "Check delivery", delivery=d["label"])
    for s in outs:
        try:
            o = json.loads(s["detail"])
        except ValueError:
            continue
        d = deliv.get(s["task_id"]) or {}
        add("ready", s["task_id"], f"{o.get('type', 'output')}: {o.get('subject') or o.get('path')}",
            f"{s['agent']} produced it" + (f" for {o['to']}" if o.get("to") else "") + "." + (f" {d['reason']}" if d else ""),
            "Open", delivery=d.get("label"))
    for f in sorted((OUT_DIR / "skill-drafts").glob("*.md"))[:5]:
        if not (ROOT / "skills" / f.stem / "SKILL.md").exists():
            body = f.read_text(encoding="utf-8")
            src = re.search(r"^tasks: ([\d ]+)$", body, re.M)
            add("ready", None, f"Skill draft: {f.stem}", "Seen three successful runs of the same workflow. Not active until you approve it.",
                "Preview", f.stem, preview=body[:1500], skill=f.stem, sources=[int(x) for x in src[1].split()] if src else [])
    return out


def live_tasks(m) -> list[dict]:
    """The latest 12, plus any older task that still needs the user or failed, so it stays one tap away."""
    recent = m.tasks(12)
    seen = {t["id"] for t in recent}
    att = [t for t in m.tasks(200) if t["id"] not in seen and t["status"] in
           ("waiting_approval", "needs_info", "needs_confirmation", "running", "failed", "partial", "error")]
    return recent + att[:12]


def make_handler(base):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            pass

        def _send(self, code: int, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False, default=str).encode()
            self.send_response(code)
            self.send_header("Content-Type", f"{ctype}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            if getattr(self, "new_sid", None):
                self.send_header("Set-Cookie", f"demo_sid={self.new_sid}; Max-Age={SESSION_TTL}; Path=/; HttpOnly; Secure; SameSite=Strict")
            self.end_headers()
            self.wfile.write(data)

        def _bad_host(self) -> bool:
            # DNS rebinding: a foreign site resolving to 127.0.0.1 still sends its own Host name
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
            return host not in ("localhost", "127.0.0.1", "::1") and host != PUBLIC_HOST

        def _office(self):
            c = re.search(r"(?:^|;\s*)demo_sid=([\w-]{20,64})", self.headers.get("Cookie") or "")
            office, self.new_sid = visitor_office(base, c[1] if c else None)
            return office

        def _client(self) -> str:
            # Render puts the visitor's address first in X-Forwarded-For; locally there is no public demo
            return (self.headers.get("X-Forwarded-For") or self.client_address[0]).split(",")[0].strip()

        def do_GET(self):
            if self._bad_host():
                return self._send(403, {"error": "forbidden host"})
            office = self._office()
            m, path = office.memory, self.path.split("?")[0]
            if path in ("/", "/index.html"):
                return self._send(200, UI.read_bytes(), "text/html")
            if ma := re.fullmatch(r"/assets/([a-z_]+)\.(png|json)", path):  # sprite sheets; the pattern allows no paths
                f = UI.parent / "assets" / f"{ma[1]}.{ma[2]}"
                if f.is_file():
                    return self._send(200, f.read_bytes(), "image/png" if ma[2] == "png" else "application/json")
            if path == "/api/agents":
                return self._send(200, agent_rows(office))
            if path == "/api/live":  # one poll for the live office: who works, what flows, what is scheduled
                snap = budget_snapshot(m, office.cfg)
                return self._send(200, {"agents": agent_rows(office), "steps": m.recent_steps(80),
                                        "tasks": live_tasks(m), "approvals": m.approvals("pending"), "decided": [r for r in m.approvals(None) if r["status"] != "pending"][:4],
                                        "jobs": m.jobs(30), "wall": welcome_wall(office), "mode": "demo" if office.router.mock else "live",
                                        "budget": {k: snap[k] for k in ("spent_this_month_usd", "monthly_budget_usd",
                                                                        "remaining_usd", "mode")}})
            if path == "/api/today":
                return self._send(200, today(m))
            if path == "/api/brief":  # the manager's summary from stored records; opening it calls no model
                from .briefing import brief
                return self._send(200, brief(m))
            if path == "/api/limits":  # local strong-class counter, kept apart from the provider's real quota
                pol, lim = office.router.policy, (office.cfg.raw.get("model_policy") or {}).get("strong_limit", {})
                used = pol.strong_used(None)[1] if pol else 0
                return self._send(200, {"strong_today": used, "strong_per_day": lim.get("per_day", 3),
                                        "strong_per_task": lim.get("per_task", 1),
                                        "provider_quota": {p: {"ts": ts, "error": e[:160]} for p, (ts, e) in office.router.quota.items()}})
            if path == "/api/tasks":  # history: search by text or #id, filter by status
                qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
                return self._send(200, m.tasks(100, (qs.get("q") or [""])[0][:200], (qs.get("status") or [""])[0][:40]))
            if mt := re.fullmatch(r"/api/task/(\d+)", path):
                tid = int(mt[1])
                return self._send(200, {"task": m.task(tid), "steps": m.steps(tid),
                                        "outputs": [s for s in m.steps(tid) if s["kind"] == "output"],
                                        "approvals": [a for a in m.approvals(None) if a["task_id"] == tid]})
            if path == "/api/approvals":
                return self._send(200, m.approvals("pending"))
            if path == "/api/budget":
                snap = budget_snapshot(m, office.cfg)
                snap["by_agent"] = m.spend_by("agent")
                snap["by_model"] = m.spend_by("model")
                return self._send(200, snap)
            if path == "/api/reports":
                return self._send(200, m.reports(20))
            return self._send(404, {"error": "not found"})

        def do_POST(self):
            # Only same-origin requests from the panel (blocks drive-by POSTs from other sites).
            origin = self.headers.get("Origin", "")
            if self._bad_host():
                return self._send(403, {"error": "forbidden host"})
            if origin and not re.match(r"^http://(localhost|127\.0\.0\.1)(:\d+)?$", origin) and \
                    not (PUBLIC_HOST and origin == f"https://{PUBLIC_HOST}"):
                return self._send(403, {"error": "forbidden origin"})
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if length < 0 or (PUBLIC_HOST and length > 20_000):  # the public demo takes short tasks, not uploads
                return self._send(413 if length > 0 else 400, {"error": "bad request size"})
            body = json.loads(self.rfile.read(length) or b"{}") if length else {}
            path = self.path.split("?")[0]
            office = self._office()
            if PUBLIC_HOST:
                if path.startswith("/api/jobs"):  # schedules belong to a real office, not a shared demo
                    return self._send(403, {"error": "scheduling is off in the public demo; run the office locally"})
                if path.startswith("/api/skill/"):  # skills are files on the shared server
                    return self._send(403, {"error": "skills cannot be activated in the public demo; run the office locally"})
                if re.fullmatch(r"/api/(ask|chat|scenarios/run|task/\d+/(retry|resume))", path) and not rate_ok(self._client()):
                    return self._send(429, {"error": f"demo limit: {RATE_N} tasks per {RATE_WINDOW // 60} minutes"})
            if path == "/api/ask":
                text = (body.get("text") or "").strip()
                if not text:
                    return self._send(400, {"error": "empty task"})
                to = body.get("to") or None
                if to and to != "secretary" and to not in {a.name for a in office.workers()}:
                    return self._send(400, {"error": f"unknown agent {to}"})
                ans = office.ask(text, source="panel", to=to, strong=body.get("strong") is True)
                return self._send(200, {"task_id": ans.task_id, "status": ans.status, "text": ans.text,
                                        "agents": ans.agents})
            if path == "/api/chat":
                to, text = body.get("to"), (body.get("text") or "").strip()
                if to not in CHAT_TO or not text or len(text) > 2000:
                    return self._send(400, {"error": "to must be secretary or general_manager; text 1-2000 chars"})
                if to == "secretary":  # the secretary plans and hands the work to the right agents
                    tid = body.get("task_id")
                    ans = office.ask(text, source="chat", task_id=tid if isinstance(tid, int) else None)
                    return self._send(200, {"text": ans.text, "status": ans.status, "agents": ans.agents,
                                            "task_id": ans.task_id})
                from .secretary import STATUS
                if STATUS.match(text):  # the manager's brief from records, no model call
                    ans = office.ask(text, source="chat")
                    return self._send(200, {"text": ans.text, "status": ans.status, "agents": ["general_manager"], "task_id": ans.task_id})
                return self._send(200, {"text": office.run_agent("general_manager", text, source="chat"),
                                        "status": "done", "agents": ["general_manager"]})
            if path == "/api/jobs":
                code, out = new_job(office, body)
                return self._send(code, out)
            if mt := re.fullmatch(r"/api/jobs/(\d+)/(cancel|pause|resume)", path):
                want = {"cancel": ("scheduled", "paused"), "pause": ("scheduled",), "resume": ("paused",)}[mt[2]]
                job = next((j for j in office.memory.jobs(500) if j["id"] == int(mt[1])), None)
                if not job or job["status"] not in want:
                    return self._send(409, {"error": f"job is {job['status'] if job else 'missing'}"})
                office.memory.update_job(job["id"], status={"cancel": "cancelled", "pause": "paused", "resume": "scheduled"}[mt[2]])
                return self._send(200, {"ok": True})
            if mt := re.fullmatch(r"/api/task/(\d+)/scenario", path):  # draft only; nothing is written
                from .scenario import from_task
                try:
                    return self._send(200, from_task(office.memory, int(mt[1])))
                except ValueError as exc:
                    return self._send(404, {"error": str(exc)})
            if path in ("/api/scenarios", "/api/scenarios/run"):  # replay uses mock models and its own memory DB
                from .scenario import replay, save
                try:
                    if path == "/api/scenarios" and PUBLIC_HOST:  # visitors replay; they never write files into the repo
                        return self._send(403, {"error": "saving scenarios is off in the public demo"})
                    saved = save(body) if path == "/api/scenarios" else None
                    return self._send(200, {"saved": saved, **replay(body)})
                except (ValueError, KeyError, FileExistsError) as exc:
                    return self._send(400, {"error": str(exc) or "a scenario with this name exists"})
            if mt := re.fullmatch(r"/api/skill/([a-z0-9-]{2,48})/activate", path):
                if not (OUT_DIR / "skill-drafts" / f"{mt[1]}.md").is_file():
                    return self._send(404, {"error": "no such draft"})
                # not run here: it waits in the approval queue like every other irreversible step
                aid = office.memory.request_approval(None, "skill_drafter", "skill_activate", {"name": mt[1]})
                return self._send(200, {"approval_id": aid})
            if mt := re.fullmatch(r"/api/task/(\d+)/resume", path):
                tk = office.memory.task(int(mt[1]))
                if not tk or tk["status"] != "failed" or "Interrupted by a restart" not in (tk["result"] or ""):
                    return self._send(409, {"error": "only a task a restart interrupted can be resumed"})
                try:
                    ans = office.secretary.resume(tk["id"])
                except ValueError as exc:
                    return self._send(409, {"error": str(exc)})
                return self._send(200, {"task_id": ans.task_id, "status": ans.status, "text": ans.text})
            if mt := re.fullmatch(r"/api/task/(\d+)/(cancel|retry)", path):
                m = office.memory
                t = m.task(int(mt[1]))
                if not t:
                    return self._send(404, {"error": "no such task"})
                if mt[2] == "cancel":  # stops it and turns down what it was waiting to send
                    if t["status"] not in ("running", "needs_info", "needs_confirmation", "waiting_approval"):
                        return self._send(409, {"error": f"task is {t['status']}"})
                    for a in m.approvals("pending"):
                        if a["task_id"] == t["id"]:
                            office.reject(a["id"])
                    m.step(t["id"], "user", "cancel", "cancelled from the panel")
                    m.finish_task(t["id"], "cancelled", "Cancelled by the user.")
                    return self._send(200, {"task_id": t["id"], "status": "cancelled"})
                if t["status"] not in ("failed", "partial", "error", "cancelled", "running"):
                    return self._send(409, {"error": f"task is {t['status']}"})
                ans = office.ask(t["text"], source="retry")  # a fresh run; the old record stays as it was
                return self._send(200, {"task_id": ans.task_id, "status": ans.status, "text": ans.text, "retry_of": t["id"]})
            if mt := re.fullmatch(r"/api/(approve|reject)/(\d+)", path):
                fn = office.approve if mt[1] == "approve" else office.reject
                return self._send(200, {"result": fn(int(mt[2]))})
            return self._send(404, {"error": "not found"})
    return H


def public_host() -> str:
    """OFFICE_PUBLIC_HOST: one exact host name (e.g. agents-workflow.onrender.com) the panel also answers on. Only in the
    public demo (mock models, synthetic data, no .env, its own database and output folder); never with real data."""
    host = os.environ.get("OFFICE_PUBLIC_HOST", "")
    if not host and os.environ.get("OFFICE_PUBLIC_DEMO") == "1":  # on Render the service's own host name, set by Render
        host = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "")
    host = host.strip().lower()
    if not host:
        return ""
    if not re.fullmatch(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+", host):
        raise SystemExit(f"OFFICE_PUBLIC_HOST must be one plain host name, got {host!r}")
    need = {"OFFICE_PUBLIC_DEMO": "1", "OFFICE_DEMO": "1", "OFFICE_MOCK": "1", "OFFICE_NO_DOTENV": "1"}
    bad = [k for k, v in need.items() if os.environ.get(k) != v] + \
        [k for k in ("OFFICE_DB", "OFFICE_OUT") if not os.environ.get(k) or os.environ[k] == ":memory:" and k == "OFFICE_OUT"]
    if bad:
        raise SystemExit(f"OFFICE_PUBLIC_HOST is only allowed in the public demo; set {', '.join(bad)} (see README, Render)")
    return host


PUBLIC_HOST = ""


def serve(office, port: int = 8765, scheduler: bool = True) -> None:
    global PUBLIC_HOST
    PUBLIC_HOST = public_host()
    lost = office.memory.recover()
    if lost["tasks"] or lost["jobs"]:
        print(f"Recovered after a restart: {lost['tasks']} interrupted task(s) marked failed, {lost['jobs']} job(s) rescheduled")
    if os.environ.get("OFFICE_DEMO") == "1":
        from .demo import seed
        seed(office.memory)
    if scheduler:
        from .scheduler import start_background
        start_background(office)
    host = os.environ.get("OFFICE_HOST", "127.0.0.1")  # Docker sets 0.0.0.0; compose publishes on 127.0.0.1 only
    httpd = ThreadingHTTPServer((host, port), make_handler(office))
    print(f"Agent Office panel → http://localhost:{port}  (scheduler {'on' if scheduler else 'off'}, Ctrl+C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
