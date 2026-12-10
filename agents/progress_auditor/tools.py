"""Progress Auditor: repeated errors, hand-off loops and blocked steps, from stored steps only."""
import json
import re
from collections import Counter

from office.tools import REGISTRY, S, tool

ASK = re.compile(r"^ask_colleague\(.*?\"name\": \"(\w+)\"")


def findings(steps: list[dict], pending_approvals: int) -> dict:
    steps = sorted(steps, key=lambda s: s["ts"])
    out = []
    errs = Counter((s["agent"], re.sub(r"\d+", "#", (s["detail"] or "")[:80])) for s in steps
                   if s["kind"] == "error" or (s["kind"] == "tool" and "→ error" in (s["detail"] or "")))
    out += [{"kind": "repeated_error", "agent": a, "times": n, "why": f"{a} hit the same error {n} times: {e[:60]}"} for (a, e), n in errs.items() if n >= 2]
    hops = [(s["agent"], m[1]) for s in steps if s["kind"] == "tool" and (m := ASK.match(s["detail"] or ""))]
    outputs = sum(1 for s in steps if s["kind"] == "output")
    for (a, b), n in Counter(tuple(sorted(h)) for h in hops).items():
        if n >= 3 and not outputs:
            out.append({"kind": "handoff_loop", "agents": [a, b], "times": n, "why": f"{a} and {b} handed the task back and forth {n} times without an output"})
    out += [{"kind": "blocked", "agent": s["agent"], "why": f"{s['agent']} could not start: {s['detail']}"} for s in steps if s["kind"] == "skipped"]
    uncertain = [s for s in steps if s["kind"] == "tool" and (m := re.match(r"(\w+)\(", s["detail"] or "")) and m[1] in REGISTRY
                 and REGISTRY[m[1]].irreversible and "→ error" in s["detail"]]
    options = ["ask_user", "stop"]
    if out and not pending_approvals and not uncertain:
        options.insert(0, "replan_once")  # one limited re-plan; never when a side effect waits or is uncertain
    return {"findings": out, "options": options if out else [], "pending_approvals": pending_approvals, "uncertain_side_effects": len(uncertain)}


@tool("progress_check", "Find repeated errors, hand-off loops and blocked steps in a task; write the reason into its trace.",
      {"task_id": S("task id", "integer")}, ["task_id"])
def progress_check(ctx, task_id: int):
    task_id = int(task_id)
    pending = sum(1 for a in ctx.memory.approvals("pending") if a["task_id"] == task_id)
    res = findings(ctx.memory.steps(task_id), pending)
    if res["findings"]:
        ctx.memory.step(task_id, ctx.agent, "progress", json.dumps(res, ensure_ascii=False)[:1000])
    return res
