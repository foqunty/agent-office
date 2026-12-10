"""General manager's own tools: per-department activity summary from the trace (no guessing)."""
import time

from office.tools import S, tool


@tool("department_summary", "Per department in the last N hours: LLM calls, tool calls, errors, approvals, cost.",
      {"hours": S("look back N hours", "integer")})
def department_summary(ctx, hours: int = 3):
    since = time.time() - hours * 3600
    dept = {a.name: a.department for a in ctx.cfg.agents.values()}
    rows = ctx.memory._all("SELECT agent, kind, cost FROM steps WHERE ts>=?", (since,))
    out: dict = {}
    for r in rows:
        d = out.setdefault(dept.get(r["agent"], "other"), {"llm": 0, "tool": 0, "errors": 0, "approvals": 0, "cost_usd": 0.0, "agents": set()})
        d["agents"].add(r["agent"])
        d["cost_usd"] += r["cost"] or 0
        key = {"llm": "llm", "tool": "tool", "error": "errors", "approval": "approvals"}.get(r["kind"])
        if key:
            d[key] += 1
    return {k: {**v, "agents": sorted(v["agents"]), "cost_usd": round(v["cost_usd"], 6)} for k, v in out.items()} or "no activity"


@tool("office_brief", "Office brief from stored records: counts, at most three items that need the user (reason, "
      "next step, task id, last specialist step), ready outputs. Read-only: approves, retries and starts nothing.", {},
      untrusted=True)
def office_brief(ctx):
    from office.briefing import brief
    b = brief(ctx.memory)
    ids = {i["task_id"] for i in b["top"] + b["ready"] if i.get("task_id")}
    private = {n for n, a in ctx.cfg.agents.items() if a.private}
    if any(s["agent"] in private for t in ids for s in ctx.memory.steps(t)):
        ctx.extra["private"] = True  # step text from mail or chat agents keeps the rest of this task private
    return b
