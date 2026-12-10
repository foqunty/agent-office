"""Memory Auditor: provenance, visibility, conflicts and versions of stored preferences."""
import re
from collections import defaultdict

from office.tools import S, tool


def _readers(cfg, scope: str) -> list[str]:
    names = [n for n in cfg.agents if n != "secretary"]
    if not scope:
        return ["all agents"]
    if scope == "private":
        return [n for n in names if cfg.agents[n].private]
    if scope.startswith("agents:"):
        return scope[7:].split(",")
    return []


@tool("memory_audit", "List stored preferences with source, task, scope, readers, conflicts and version count.", {}, [])
def memory_audit(ctx):
    rows, fam = [], defaultdict(list)
    for r in ctx.memory.pref_rows():
        if r["key"].startswith("__"):
            continue  # internal markers, not user preferences
        rows.append({"key": r["key"], "value": r["value"], "source": r["source"] or "unknown", "task_id": r["task_id"],
                     "scope": r["scope"] or "shared", "readers": _readers(ctx.cfg, r["scope"] or ""),
                     "versions": len(ctx.memory.pref_history(r["key"]))})
        fam[re.sub(r"[^a-z0-9]+", " ", r["key"].lower()).strip()].append(r)
    conflicts = [{"keys": [r["key"] for r in g], "values": [r["value"] for r in g]} for g in fam.values()
                 if len({r["value"].strip().lower() for r in g}) > 1]
    wide = [r["key"] for r in rows if r["source"].startswith("agent:") and ctx.cfg.agents.get(r["source"][6:]) and
            ctx.cfg.agents[r["source"][6:]].private and r["scope"] != "private"]
    return {"preferences": rows, "conflicts": conflicts, "private_source_but_shared": wide}


@tool("memory_revert", "Restore an older value of a preference from its version history.",
      {"key": S("preference key"), "version": S("version id from the history", "integer")}, ["key", "version"], irreversible=True)
def memory_revert(ctx, key: str, version: int):
    old = next((h for h in ctx.memory.pref_history(key) if h["id"] == int(version)), None)
    if not old:
        return "error: no such version for this key"
    ctx.memory.set_pref(key, old["value"], old["scope"] or "", source=f"revert of version {old['id']}", task_id=ctx.task_id)
    return f"{key!r} is back to {old['value']!r}"
