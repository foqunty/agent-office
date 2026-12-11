"""SQLite memory: tasks, traces, preferences, reminders, approvals, reports, ledger."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from pathlib import Path

from .config import ROOT

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER PRIMARY KEY, created REAL, text TEXT, source TEXT, status TEXT,
  plan TEXT, result TEXT, cost REAL DEFAULT 0, tokens_in INTEGER DEFAULT 0,
  tokens_out INTEGER DEFAULT 0, latency REAL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS steps (
  id INTEGER PRIMARY KEY, task_id INTEGER, ts REAL, agent TEXT, kind TEXT,
  model TEXT, detail TEXT, tokens_in INTEGER DEFAULT 0, tokens_out INTEGER DEFAULT 0,
  cost REAL DEFAULT 0, latency REAL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS prefs (key TEXT PRIMARY KEY, value TEXT, updated REAL, scope TEXT DEFAULT '',
  source TEXT, task_id INTEGER);
CREATE TABLE IF NOT EXISTS pref_history (
  id INTEGER PRIMARY KEY, key TEXT, value TEXT, scope TEXT, source TEXT, task_id INTEGER, ts REAL
);
CREATE TABLE IF NOT EXISTS reminders (
  id INTEGER PRIMARY KEY, created REAL, due TEXT, text TEXT, source TEXT, done INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS approvals (
  id INTEGER PRIMARY KEY, created REAL, task_id INTEGER, agent TEXT, tool TEXT,
  args TEXT, status TEXT DEFAULT 'pending', decided REAL, result TEXT
);
CREATE TABLE IF NOT EXISTS reports (
  id INTEGER PRIMARY KEY, ts REAL, agent TEXT, title TEXT, body TEXT
);
CREATE TABLE IF NOT EXISTS sched (key TEXT PRIMARY KEY, last_run REAL);
CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY, created REAL, kind TEXT, at TEXT, repeat TEXT, text TEXT,
  attendees TEXT, status TEXT DEFAULT 'scheduled', fired REAL, last_status TEXT DEFAULT '', result TEXT DEFAULT ''
);
"""


class Memory:
    def __init__(self, path: str | Path | None = None):
        path = path or os.environ.get("OFFICE_DB") or ROOT / "memory" / "office.db"
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(SCHEMA)
            if "scope" not in {r[1] for r in self._conn.execute("PRAGMA table_info(prefs)")}:
                # rows saved before scopes existed may hold mail or calendar details: keep them private-only
                self._conn.execute("ALTER TABLE prefs ADD COLUMN scope TEXT DEFAULT ''")
                self._conn.execute("UPDATE prefs SET scope='private'")
                self._conn.commit()
            pcols = {r[1] for r in self._conn.execute("PRAGMA table_info(prefs)")}
            for col, typ in (("source", "TEXT"), ("task_id", "INTEGER")):  # older rows keep NULL: shown as unknown, never guessed
                if col not in pcols:
                    self._conn.execute(f"ALTER TABLE prefs ADD COLUMN {col} {typ}")
            cols = {r[1] for r in self._conn.execute("PRAGMA table_info(jobs)")}
            for col in ("last_status", "result"):  # databases made before run results were kept
                if col not in cols:
                    self._conn.execute(f"ALTER TABLE jobs ADD COLUMN {col} TEXT DEFAULT ''")

    # ---- low level -------------------------------------------------------
    def _exec(self, sql: str, args: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self._conn.execute(sql, args)
            self._conn.commit()
            return cur

    def _all(self, sql: str, args: tuple = ()) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, args).fetchall()]

    # ---- tasks & traces --------------------------------------------------
    def new_task(self, text: str, source: str = "user") -> int:
        return self._exec(
            "INSERT INTO tasks(created,text,source,status) VALUES(?,?,?,?)",
            (time.time(), text, source, "running"),
        ).lastrowid

    def finish_task(self, task_id: int, status: str, result: str, plan: dict | None = None) -> None:
        agg = self._all(
            "SELECT COALESCE(SUM(cost),0) c, COALESCE(SUM(tokens_in),0) ti, "
            "COALESCE(SUM(tokens_out),0) tout FROM steps WHERE task_id=?",
            (task_id,),
        )[0]
        created = self._all("SELECT created FROM tasks WHERE id=?", (task_id,))[0]["created"]
        self._exec(
            "UPDATE tasks SET status=?, result=?, plan=?, cost=?, tokens_in=?, tokens_out=?, latency=? WHERE id=?"
            " AND (status != 'cancelled' OR ? = 'cancelled')",  # a late result never revives a cancelled task
            (status, result, json.dumps(plan or {}, ensure_ascii=False), agg["c"], agg["ti"],
             agg["tout"], time.time() - created, task_id, status),
        )

    def step(self, task_id: int | None, agent: str, kind: str, detail: str, model: str = "",
             tokens_in: int = 0, tokens_out: int = 0, cost: float = 0.0, latency: float = 0.0) -> None:
        self._exec(
            "INSERT INTO steps(task_id,ts,agent,kind,model,detail,tokens_in,tokens_out,cost,latency) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (task_id, time.time(), agent, kind, model, detail[:4000], tokens_in, tokens_out, cost, latency),
        )

    def tasks(self, limit: int = 50, q: str = "", status: str = "") -> list[dict]:
        """demo: a mock model wrote the answer; real: a real model did; last_ts: newest step (stuck checks)."""
        return self._all(
            "SELECT t.*, EXISTS(SELECT 1 FROM steps s WHERE s.task_id=t.id AND s.kind='model' AND s.detail LIKE '%\"model\": \"mock/%') demo, "
            "EXISTS(SELECT 1 FROM steps s WHERE s.task_id=t.id AND s.kind='model' AND s.detail NOT LIKE '%\"model\": \"mock/%') real, "
            "(SELECT MAX(ts) FROM steps s WHERE s.task_id=t.id) last_ts, "
            "EXISTS(SELECT 1 FROM steps s WHERE s.task_id=t.id AND s.kind='tool' AND s.detail NOT LIKE 'BLOCKED%' "
            "AND s.detail NOT LIKE '%→ error:%') tools FROM tasks t "
            "WHERE (?='' OR t.text LIKE ? OR CAST(t.id AS TEXT)=?) AND (?='' OR t.status=?) ORDER BY t.id DESC LIMIT ?",
            (q, f"%{q}%", q.lstrip("#"), status, status, limit))

    def reopen_task(self, task_id: int, text: str) -> None:
        self._exec("UPDATE tasks SET status='running', text=? WHERE id=?", (text, task_id))

    def task(self, task_id: int) -> dict | None:
        rows = self._all("SELECT * FROM tasks WHERE id=?", (task_id,))
        return rows[0] if rows else None

    def steps(self, task_id: int) -> list[dict]:
        return self._all("SELECT * FROM steps WHERE task_id=? ORDER BY id", (task_id,))

    # ---- ledger ------------------------------------------------------------
    def spend_since(self, since_ts: float) -> dict:
        return self._all(
            "SELECT COALESCE(SUM(cost),0) cost, COALESCE(SUM(tokens_in),0) tokens_in, "
            "COALESCE(SUM(tokens_out),0) tokens_out, COUNT(*) calls FROM steps WHERE kind='llm' AND ts>=?",
            (since_ts,),
        )[0]

    def agent_spend_today(self, agent: str) -> float:
        t = time.localtime()
        start = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, 0, 0, -1))
        return float(self._all("SELECT COALESCE(SUM(cost),0) c FROM steps WHERE agent=? AND kind='llm' AND ts>=?",
                               (agent, start))[0]["c"])

    def month_spend(self) -> float:
        t = time.localtime()
        start = time.mktime((t.tm_year, t.tm_mon, 1, 0, 0, 0, 0, 0, -1))
        return float(self.spend_since(start)["cost"])

    def spend_by(self, field: str, since_ts: float = 0) -> list[dict]:
        assert field in {"agent", "model"}
        return self._all(
            f"SELECT {field}, COUNT(*) calls, SUM(tokens_in) tokens_in, SUM(tokens_out) tokens_out, "
            f"ROUND(SUM(cost),6) cost FROM steps WHERE kind='llm' AND ts>=? GROUP BY {field} ORDER BY cost DESC",
            (since_ts,),
        )

    # ---- preferences (long-term memory) ----------------------------------
    def set_pref(self, key: str, value: str, scope: str = "", source: str | None = None, task_id: int | None = None) -> None:
        """scope '' = every agent; 'private' = only private agents (Gmail, WhatsApp, ...); 'agents:a,b' = only those.
        Every write is also kept in pref_history, so an older value can be restored."""
        now = time.time()
        with self._lock:
            self._conn.execute("INSERT OR REPLACE INTO prefs(key,value,updated,scope,source,task_id) VALUES(?,?,?,?,?,?)",
                               (key, value, now, scope, source, task_id))
            self._conn.execute("INSERT INTO pref_history(key,value,scope,source,task_id,ts) VALUES(?,?,?,?,?,?)",
                               (key, value, scope, source, task_id, now))
            self._conn.commit()

    def pref_rows(self) -> list[dict]:
        return self._all("SELECT key,value,scope,source,task_id,updated FROM prefs ORDER BY key")

    def pref_history(self, key: str) -> list[dict]:
        return self._all("SELECT * FROM pref_history WHERE key=? ORDER BY id DESC", (key,))

    def prefs(self, agent: str | None = None, private: bool = False) -> dict[str, str]:
        """All preferences (agent=None, for the user) or only those this agent may see."""
        rows = self._all("SELECT key,value,scope FROM prefs ORDER BY key")
        if agent is None:
            return {r["key"]: r["value"] for r in rows}
        def visible(scope: str) -> bool:
            return not scope or (scope == "private" and private) or \
                (scope.startswith("agents:") and agent in scope[7:].split(","))
        return {r["key"]: r["value"] for r in rows if visible(r["scope"] or "")}

    # ---- reminders -------------------------------------------------------
    def add_reminder(self, due: str, text: str, source: str = "") -> int:
        return self._exec(
            "INSERT INTO reminders(created,due,text,source) VALUES(?,?,?,?)", (time.time(), due, text, source)
        ).lastrowid

    def claim_reminder(self, rid: int) -> bool:
        return self._exec("UPDATE reminders SET done=1 WHERE id=? AND done=0", (rid,)).rowcount == 1

    def settle_task(self, task_id: int) -> str | None:
        """After the last approval of a task is decided, move the task out of waiting_approval."""
        rows = self._all("SELECT id,tool,status,result FROM approvals WHERE task_id=?", (task_id,))
        task = self.task(task_id)
        if not task or task["status"] != "waiting_approval" or any(r["status"] in ("pending", "running") for r in rows):
            return None
        st = [r["status"] for r in rows]
        status = "done" if all(s == "approved" for s in st) else "failed" if "failed" in st and "approved" not in st else "partial"
        note = "\n".join(f"#{r['id']} {r['tool']}: {r['status']}" + (f" ({(r['result'] or '')[:120]})" if r["result"] else "") for r in rows)
        self._exec("UPDATE tasks SET status=?, result=COALESCE(result,'') || ? WHERE id=?", (status, "\n\nApprovals:\n" + note, task_id))
        return status

    def reminders(self, include_done: bool = False) -> list[dict]:
        sql = "SELECT * FROM reminders" + ("" if include_done else " WHERE done=0") + " ORDER BY due"
        return self._all(sql)

    # ---- approvals -------------------------------------------------------
    def request_approval(self, task_id: int | None, agent: str, tool: str, args: dict) -> int:
        return self._exec(
            "INSERT INTO approvals(created,task_id,agent,tool,args) VALUES(?,?,?,?,?)",
            (time.time(), task_id, agent, tool, json.dumps(args, ensure_ascii=False)),
        ).lastrowid

    def approvals(self, status: str | None = "pending") -> list[dict]:
        if status:
            return self._all("SELECT * FROM approvals WHERE status=? ORDER BY id", (status,))
        return self._all("SELECT * FROM approvals ORDER BY id DESC LIMIT 100")

    def approval(self, approval_id: int) -> dict | None:
        rows = self._all("SELECT * FROM approvals WHERE id=?", (approval_id,))
        return rows[0] if rows else None

    def claim_approval(self, approval_id: int, status: str) -> bool:
        """Atomically move a pending approval to `status`; only one caller can win."""
        cur = self._exec("UPDATE approvals SET status=?, decided=? WHERE id=? AND status='pending'",
                         (status, time.time(), approval_id))
        return cur.rowcount == 1

    def decide_approval(self, approval_id: int, status: str, result: str = "") -> None:
        self._exec(
            "UPDATE approvals SET status=?, decided=?, result=? WHERE id=?",
            (status, time.time(), result, approval_id),
        )

    # ---- reports ---------------------------------------------------------
    def add_report(self, agent: str, title: str, body: str) -> int:
        return self._exec(
            "INSERT INTO reports(ts,agent,title,body) VALUES(?,?,?,?)", (time.time(), agent, title, body)
        ).lastrowid

    def reports(self, limit: int = 20, agent: str | None = None) -> list[dict]:
        if agent:
            return self._all("SELECT * FROM reports WHERE agent=? ORDER BY id DESC LIMIT ?", (agent, limit))
        return self._all("SELECT * FROM reports ORDER BY id DESC LIMIT ?", (limit,))

    # ---- scheduler state -------------------------------------------------
    def last_run(self, key: str) -> float:
        rows = self._all("SELECT last_run FROM sched WHERE key=?", (key,))
        return rows[0]["last_run"] if rows else 0.0

    def mark_run(self, key: str, ts: float | None = None) -> None:
        self._exec("INSERT OR REPLACE INTO sched(key,last_run) VALUES(?,?)", (key, time.time() if ts is None else ts))

    def marks(self, prefix: str) -> dict[str, float]:
        rows = self._all("SELECT key, last_run FROM sched WHERE key LIKE ?", (prefix + "%",))
        return {r["key"][len(prefix):]: r["last_run"] for r in rows}

    # ---- live office: recent steps, scheduled tasks and meetings ---------
    def recent_steps(self, limit: int = 80) -> list[dict]:
        return self._all("SELECT id, task_id, ts, agent, kind, model, substr(detail,1,300) detail "
                         "FROM steps ORDER BY id DESC LIMIT ?", (limit,))

    def add_job(self, kind: str, at: str, text: str, repeat: str = "", attendees: list[str] | None = None) -> int:
        cur = self._exec("INSERT INTO jobs(created,kind,at,repeat,text,attendees) VALUES(?,?,?,?,?,?)",
                         (time.time(), kind, at, repeat, text, json.dumps(attendees or [])))
        return cur.lastrowid

    def due_jobs(self, now_iso: str, limit: int = 100) -> list[dict]:
        """Scheduled jobs whose time has come, oldest first, so far-future jobs never push them out."""
        rows = self._all("SELECT * FROM jobs WHERE status='scheduled' AND at <= ? ORDER BY at LIMIT ?", (now_iso, limit))
        for r in rows:
            r["attendees"] = json.loads(r["attendees"] or "[]")
        return rows

    def jobs(self, limit: int = 50) -> list[dict]:
        rows = self._all("SELECT * FROM jobs ORDER BY at DESC LIMIT ?", (limit,))
        for r in rows:
            r["attendees"] = json.loads(r["attendees"] or "[]")
        return rows

    def recover(self) -> dict:
        """After a crash or restart: a task left 'running' can no longer finish, so it fails with a clear note;
        a one-off job left 'running' goes back to 'scheduled' so it fires again (sends still wait for approval)."""
        t = self._exec("UPDATE tasks SET status='failed', result=COALESCE(result,'') || ? WHERE status='running'",
                       ("Interrupted by a restart. Open the task and choose Resume: finished steps are kept, the rest run.",)).rowcount
        j = self._exec("UPDATE jobs SET status='scheduled', last_status='interrupted' WHERE status='running'").rowcount
        return {"tasks": t, "jobs": j}

    def claim_job(self, job_id: int, at: str, next_at: str | None) -> bool:
        """Atomically take a due job (one-off: scheduled -> running; daily: move `at` on). Only one caller wins."""
        if next_at:
            cur = self._exec("UPDATE jobs SET at=?, fired=?, last_status='running' WHERE id=? AND at=? AND status='scheduled'",
                             (next_at, time.time(), job_id, at))
        else:
            cur = self._exec("UPDATE jobs SET status='running', fired=?, last_status='running' WHERE id=? AND at=? AND status='scheduled'",
                             (time.time(), job_id, at))
        return cur.rowcount == 1

    def update_job(self, job_id: int, **fields) -> None:
        cols = ", ".join(f"{k}=?" for k in fields)
        self._exec(f"UPDATE jobs SET {cols} WHERE id=?", (*fields.values(), job_id))
