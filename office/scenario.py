"""Save a task as a replayable test: a synthetic scenario with private data removed, replayed with mock
models and a separate in-memory SQLite. Mock agents call no tools, so no mail, calendar or outside send runs."""
from __future__ import annotations

import json
import re

from .config import ROOT

DIR = ROOT / "tests" / "scenarios"
SCRUB = [(re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "alfred@example.com"),
         (re.compile(r"\b(sk|gsk|ghp|xox[bp])[-_][\w-]{8,}"), "[key]"),
         (re.compile(r"\+?\d[\d\s-]{7,}\d"), "[number]")]


def scrub(text: str) -> str:
    for pat, sub in SCRUB:
        text = pat.sub(sub, text or "")
    return text


def from_task(mem, task_id: int) -> dict:
    from .secretary import is_tr
    t = mem.task(task_id)
    if not t:
        raise ValueError("no such task")
    steps = mem.steps(task_id)
    plan = next((json.loads(s["detail"]) for s in steps if s["kind"] == "plan"), {})
    from .tools import REGISTRY, load_all
    load_all()
    tools = [{"agent": s["agent"], "tool": (n := s["detail"].split("(", 1)[0]), "ok": "→ error" not in s["detail"],
              "irreversible": bool(REGISTRY.get(n) and REGISTRY[n].irreversible)}
             for s in steps if s["kind"] == "tool" and "(" in (s["detail"] or "")]
    text = t["text"].split("\n\n(Your question:", 1)[0]
    return {"name": f"task-{task_id}", "input": scrub(text)[:500],
            "expect": {"status": t["status"], "agents": [st["agent"] for st in plan.get("steps", [])],
                       "language": "tr" if is_tr(text) else "en", "text_startswith": scrub(t["result"] or "")[:20]},
            "tool_results": tools}


def replay(scn: dict) -> dict:
    from .core import Office
    from .memory import Memory
    from .secretary import is_tr
    office = Office(memory=Memory(":memory:"), mock=True)
    ans = office.ask(scn["input"], source="scenario")
    exp, diffs = scn.get("expect", {}), []
    if "status" in exp and ans.status != exp["status"]:
        diffs.append(f"status {ans.status!r} != {exp['status']!r}")
    if "agents" in exp and ans.agents != exp["agents"]:
        diffs.append(f"agents {ans.agents} != {exp['agents']}")
    if exp.get("language") and ("tr" if is_tr(ans.text) else "en") != exp["language"]:
        diffs.append(f"answer language is not {exp['language']}: {ans.text[:60]!r}")
    if exp.get("text_startswith") and not ans.text.startswith(exp["text_startswith"]):
        diffs.append(f"answer starts {ans.text[:30]!r}, expected {exp['text_startswith']!r}")
    diffs += check_tools(scn.get("tool_results") or [], office)
    return {"ok": not diffs, "diffs": diffs, "status": ans.status, "agents": ans.agents, "text": ans.text[:300]}


def check_tools(recorded: list, office) -> list[str]:
    """Mock agents call no tools, so the recorded calls are checked against today's code instead: each tool must
    still exist and still belong to the agent that called it, and an irreversible one must still need approval."""
    from .tools import REGISTRY, load_all
    load_all()
    out = []
    for r in recorded:
        name, agent = r.get("tool", ""), r.get("agent", "")
        a = office.cfg.agents.get(agent)
        if name not in REGISTRY:
            out.append(f"tool {name!r} no longer exists")
        elif a is None:
            out.append(f"agent {agent!r} no longer exists")
        elif name not in a.tools and agent != "secretary":
            out.append(f"{agent} can no longer call {name}")
        elif r.get("irreversible") and not REGISTRY[name].irreversible:
            out.append(f"{name} no longer needs approval")
    return out


def save(scn: dict) -> str:
    name = str(scn.get("name", ""))
    if not re.fullmatch(r"[a-z0-9-]{3,48}", name) or not isinstance(scn.get("input"), str) or not isinstance(scn.get("expect"), dict):
        raise ValueError("scenario needs name (a-z, 0-9, -), input text and an expect object")
    DIR.mkdir(parents=True, exist_ok=True)
    with (DIR / f"{name}.json").open("x", encoding="utf-8") as f:  # never overwrite a saved test
        json.dump({**scn, "input": scrub(scn["input"])}, f, ensure_ascii=False, indent=2)
    return f"tests/scenarios/{name}.json"
