"""Backup Restore Verifier: restore into a temp folder, check integrity, schema and readability."""
import datetime as dt
import shutil
import sqlite3
import tempfile
from pathlib import Path

from office.config import ROOT
from office.memory import SCHEMA
from office.tools import S, tool

TABLES = ("tasks", "approvals", "prefs")
BACKUPS = ROOT / "memory" / "backups"


def _expected() -> dict:
    con = sqlite3.connect(":memory:"); con.executescript(SCHEMA)
    out = {t: {r[1] for r in con.execute(f"PRAGMA table_info({t})")} for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    con.close(); return out


@tool("backup_verify", "Restore a SQLite backup into a temp folder and check integrity, schema and record readability. Read-only for the live DB.",
      {"path": S("backup file name in memory/backups; empty = newest")}, [])
def backup_verify(ctx, path: str = ""):
    folder = BACKUPS.resolve()
    src = (folder / Path(path).name).resolve() if path else max(folder.glob("*.db"), key=lambda p: p.stat().st_mtime, default=None)
    if not src or not src.is_file() or src.parent != folder:  # only files in memory/backups, never an arbitrary path
        return "error: no such backup in memory/backups"
    report = {"backup": src.name, "backup_date": dt.datetime.fromtimestamp(src.stat().st_mtime).isoformat(timespec="minutes"), "checks": {}, "counts": {}}
    with tempfile.TemporaryDirectory(prefix="restore-") as tmp:
        copy = Path(tmp) / "restored.db"
        shutil.copy2(src, copy)
        try:
            con = sqlite3.connect(f"file:{copy}?mode=ro", uri=True)
            res = con.execute("PRAGMA integrity_check").fetchone()[0]
            report["checks"]["integrity"] = "ok" if res == "ok" else f"failed: {res[:120]}"
            have = {t: {r[1] for r in con.execute(f"PRAGMA table_info({t})")} for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        except sqlite3.DatabaseError as exc:
            report["checks"]["integrity"] = f"failed: {exc}"
            report["ok"] = False
            return report
        missing = {t: sorted(cols - have.get(t, set())) for t, cols in _expected().items() if cols - have.get(t, set())}
        report["checks"]["schema"] = "ok" if not missing else f"missing: {missing}"
        for t in TABLES:
            try:
                rows = con.execute(f"SELECT * FROM {t}").fetchall()  # reads every row, so damaged pages show up here
                report["counts"][t] = len(rows)
                report["checks"][f"read_{t}"] = "ok"
            except sqlite3.DatabaseError as exc:
                report["checks"][f"read_{t}"] = f"failed: {exc}"
        try:
            last = con.execute("SELECT MAX(created) FROM tasks").fetchone()[0]
            if last:
                report["newest_task"] = dt.datetime.fromtimestamp(last).isoformat(timespec="minutes")
        except sqlite3.DatabaseError:
            pass
        con.close()
    report["ok"] = all(v == "ok" for v in report["checks"].values())
    return report
