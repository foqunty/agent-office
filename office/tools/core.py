"""Memory, reminders, skills and reports — available to every agent."""
from __future__ import annotations

import datetime as dt
from pathlib import Path
import json
import os
import re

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


SKILL_SOURCES: dict = {}  # set from office.yaml `skill_sources` by Office; empty = repo skills only


def _front(f: Path) -> dict:
    meta = {}
    for line in f.read_text(encoding="utf-8", errors="replace").splitlines()[1:12]:
        if line.strip() == "---":
            break
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip().strip('"')
    return meta


def skill_files(src: dict | None = None) -> dict[str, tuple[Path, str]]:
    """name -> (SKILL.md, description) from the repo, local skill folders and enabled Claude plugins.
    Only SKILL.md is read: hooks, commands and MCP servers of a plugin are never loaded or copied."""
    src = SKILL_SOURCES if src is None else src
    out: dict[str, tuple[Path, str]] = {}
    for f in sorted((ROOT / "skills").glob("*/SKILL.md")):
        out[f.parent.name] = (f, _front(f).get("description", ""))
    for d in src.get("folders", []):
        for f in sorted(Path(d).expanduser().glob("*/SKILL.md")):
            out.setdefault(f.parent.name, (f, _front(f).get("description", "")))
    cache, settings = src.get("plugin_cache"), src.get("claude_settings")
    if cache and settings and Path(settings).expanduser().exists():
        on = {k for k, v in json.loads(Path(settings).expanduser().read_text()).get("enabledPlugins", {}).items() if v}
        for vers in sorted(Path(cache).expanduser().glob("*/*/*"), key=lambda p: p.stat().st_mtime):  # newest version wins
            market, plugin = vers.parent.parent.name, vers.parent.name
            if f"{plugin}@{market}" not in on:
                continue  # installed but off, or not ours: never offered
            for f in vers.rglob("SKILL.md"):
                if "node_modules" in f.parts or len(f.relative_to(vers).parts) > 5:
                    continue
                m = _front(f)
                out[f"{plugin}:{m.get('name') or f.parent.name}"] = (f, m.get("description", ""))
    return out


def list_skills() -> dict[str, str]:
    """name -> one-line description (only the front matter is read: progressive disclosure)."""
    return {k: d for k, (_, d) in skill_files().items()}


def skill_why_missing(name: str, src: dict | None = None) -> str:
    src = SKILL_SOURCES if src is None else src
    plugin = name.split(":")[0]
    settings = src.get("claude_settings")
    if ":" in name and settings and Path(settings).expanduser().exists():
        st = json.loads(Path(settings).expanduser().read_text()).get("enabledPlugins", {})
        if any(k.split("@")[0] == plugin and v is False for k, v in st.items()):
            return "plugin installed but turned off"
    return "not installed on this machine"


# a task loads at most one skill per group: the first one the agent is allowed that this machine has
SKILL_GROUPS = [
    ("design", r"\b(ui|ux|tasar[iı]m|design|aray[uü]z|sayfa|page|layout|css|panel|ekran|screen)\b",
     ["taste-skill:design-taste-frontend", "ui-ux-pro-max:ui-ux-pro-max"]),
    ("ui-check", r"\b(ui|aray[uü]z|tasar[iı]m|design|sayfa|page)\b", ["unslop-anything:unslop-anything"]),
    ("workflow", r"\b(mimari|architecture|diagram|bug|hata|debug|test|refactor|review|incele)\b",
     ["archify", "superpowers:systematic-debugging", "agent-skills:code-review-and-quality"]),
    ("copy", r"\b(metin|copy|caption|post|reklam|ad|kampanya|campaign|landing|e-?posta|newsletter)\b",
     ["marketing-skills:copywriting", "marketing-skills:social"]),
    ("text-check", r"\b(metin|copy|caption|post|yaz[iı]|text|blog)\b", ["humanizer:humanizer"]),
    ("research", r"\b(trend|g[uü]ndem|son 30|last 30|reddit|x\.com)\b", ["last30days:last30days"]),
    ("security", r"\b(g[uü]venlik|security|audit|zafiyet|secret|s[iı]z[iı]nt[iı])\b", ["security-audit"]),
]
SKILL_CAP = 6000  # chars of a skill put into the context


def pick_skills(task: str, allowed: list[str], src: dict | None = None) -> list[tuple[str, str]]:
    """[(name, "" when loaded, else why it is unavailable)] for the groups this task matches; nothing for a plain chat."""
    import re
    have, out = skill_files(src), []
    for _, rx, names in SKILL_GROUPS:
        cand = [n for n in names if n in allowed]
        if not cand or not re.search(rx, task, re.I):
            continue
        hit = next((n for n in cand if n in have), None)
        out.append((hit, "") if hit else (cand[0], skill_why_missing(cand[0], src)))
    return out


@tool("load_skill", "Load the full instructions of a skill by name, only when you need it.",
      {"name": S("skill name from your list")}, ["name"])
def load_skill(ctx, name: str):
    spec = ctx.cfg.agents.get(ctx.agent) if ctx.cfg else None
    if spec and name not in spec.skills:
        ctx.memory.step(ctx.task_id, ctx.agent, "skill", f"unavailable: {name} (not on this agent's list)")
        return f"{name!r} is not on your skill list: {', '.join(spec.skills)}"
    hit = skill_files().get(name)
    if not hit:
        ctx.memory.step(ctx.task_id, ctx.agent, "skill", f"unavailable: {name} ({skill_why_missing(name)})")
        return f"no skill named {name!r} here ({skill_why_missing(name)})"
    ctx.memory.step(ctx.task_id, ctx.agent, "skill", f"loaded skill {name}")
    return hit[0].read_text(encoding="utf-8", errors="replace")[:SKILL_CAP]


@tool("write_report", "Save a report for the general manager / user.",
      {"title": S("title"), "body": S("markdown body")}, ["title", "body"])
def write_report(ctx, title: str, body: str):
    rid = ctx.memory.add_report(ctx.agent, title, body)
    out = os.environ.get("OFFICE_REPORTS_DIR", "").strip()   # opt-in: also keep each report as a .md file here
    if out:
        folder = Path(out).expanduser()
        folder.mkdir(parents=True, exist_ok=True)
        slug = re.sub(r"[^\w-]+", "-", title.lower()).strip("-")[:60] or "report"
        path = folder / f"{dt.date.today().isoformat()}-{rid}-{slug}.md"
        path.write_text(f"# {title}\n\n_{ctx.agent}, report #{rid}_\n\n{body}\n", encoding="utf-8")
        return f"report #{rid} saved and written to {path}"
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
