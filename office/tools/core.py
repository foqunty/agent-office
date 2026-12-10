"""Memory, reminders, skills and reports — available to every agent."""
from __future__ import annotations

import datetime as dt

from ..config import ROOT
from . import S, tool


@tool("remember", "Store a long-term user preference (e.g. 'no meetings Monday morning').",
      {"key": S("short key"), "value": S("the preference")}, ["key", "value"])
def remember(ctx, key: str, value: str):
    from . import injection_flags
    flags = injection_flags(f"{key} {value}")
    if flags:
        return f"refused: this looks like an instruction, not a preference ({', '.join(flags)})"
    spec = ctx.cfg.agents.get(ctx.agent)
    private = bool((spec and spec.private) or (ctx.extra or {}).get("private"))  # mail/calendar details stay private
    ctx.memory.set_pref(key[:80], value[:300], "private" if private else "", source=f"agent:{ctx.agent}", task_id=ctx.task_id)
    return f"saved preference {key!r}" + (" (private agents only)" if private else "")


@tool("list_preferences", "List the user's stored long-term preferences.")
def list_preferences(ctx):
    spec = ctx.cfg.agents.get(ctx.agent)
    return ctx.memory.prefs(ctx.agent, bool(spec and spec.private)) or "no preferences stored"


@tool("add_reminder", "Create a reminder. due is ISO date-time like 2026-12-10T09:00.",
      {"due": S("ISO date-time"), "text": S("what to remind"), "source": S("where it came from")},
      ["due", "text"])
def add_reminder(ctx, due: str, text: str, source: str = ""):
    rid = ctx.memory.add_reminder(due, text, source or ctx.agent)
    return f"reminder #{rid} set for {due}"


@tool("list_reminders", "List open reminders.", untrusted=True)
def list_reminders(ctx):
    return ctx.memory.reminders() or "no open reminders"


@tool("today", "Current local date, time and weekday.")
def today(ctx):
    now = dt.datetime.now()
    return now.strftime("%Y-%m-%d %H:%M, %A")


def list_skills() -> dict[str, str]:
    """name -> one-line description (only the front matter is read: progressive disclosure)."""
    out = {}
    for f in sorted((ROOT / "skills").glob("*/SKILL.md")):
        desc = ""
        for line in f.read_text(encoding="utf-8").splitlines()[:8]:
            if line.startswith("description:"):
                desc = line.split(":", 1)[1].strip()
        out[f.parent.name] = desc
    return out


@tool("load_skill", "Load the full instructions of a skill by name, only when you need it.",
      {"name": S("skill folder name")}, ["name"])
def load_skill(ctx, name: str):
    path = ROOT / "skills" / name / "SKILL.md"
    if not path.exists():
        return f"no skill named {name!r}. Available: {', '.join(list_skills())}"
    ctx.memory.step(ctx.task_id, ctx.agent, "skill", f"loaded skill {name}")
    return path.read_text(encoding="utf-8")


@tool("write_report", "Save a report for the general manager / user.",
      {"title": S("title"), "body": S("markdown body")}, ["title", "body"])
def write_report(ctx, title: str, body: str):
    rid = ctx.memory.add_report(ctx.agent, title, body)
    return f"report #{rid} saved"


@tool("read_reports", "Read the latest reports written by agents.",
      {"agent": S("optional agent name filter"), "limit": S("max reports", "integer")}, untrusted=True)
def read_reports(ctx, agent: str = "", limit: int = 10):
    rows = ctx.memory.reports(limit=limit, agent=agent or None)
    return [{"agent": r["agent"], "title": r["title"], "body": r["body"][:1500]} for r in rows] or "no reports yet"


@tool("office_status", "Recent tasks, their status, cost and pending approvals.")
def office_status(ctx):
    tasks = [{"id": t["id"], "text": t["text"][:120], "status": t["status"], "cost": round(t["cost"] or 0, 5)}
             for t in ctx.memory.tasks(15)]
    return {"recent_tasks": tasks, "pending_approvals": len(ctx.memory.approvals("pending")),
            "open_reminders": len(ctx.memory.reminders())}


MAX_DEPTH = 2  # an agent may ask a colleague, who may ask one more; no loops beyond that


@tool("ask_colleague", "Ask another agent in the office for something you need (facts, a draft, a check). "
      "Only colleagues listed in your team. Returns their answer.",
      {"agent": S("colleague agent name"), "request": S("precise request and expected output")},
      ["agent", "request"])
def ask_colleague(ctx, agent: str, request: str):
    from ..agent import Agent
    me = ctx.cfg.agents[ctx.agent]
    if agent not in (me.colleagues or []):
        return f"{agent!r} is not in your team. Your colleagues: {', '.join(me.colleagues) or 'none'}"
    depth = int(ctx.extra.get("depth", 0))
    if depth >= MAX_DEPTH:
        return "Too deep in a chain of colleague requests; answer with what you have."
    target = ctx.cfg.agents.get(agent)
    if not target or not target.enabled:
        return f"{agent} is not available"
    ctx.memory.step(ctx.task_id, ctx.agent, "message", f"→ {agent}: {request[:300]}")
    office = ctx.extra["office"]
    result = Agent(target, office).run(f"Request from your colleague {me.title}: {request}", ctx.task_id,
                                       depth=depth + 1, private=bool(ctx.extra.get("private")),
                                       tainted=bool(ctx.extra.get("tainted")))
    if result.tainted:
        ctx.extra["tainted"] = True
    if result.private:
        ctx.extra["private"] = True  # private data is now in this agent's context: no free models from here on
    ctx.memory.step(ctx.task_id, agent, "message", f"→ {ctx.agent}: {result.text[:300]}")
    return f"{target.title} says:\n{result.text}"
