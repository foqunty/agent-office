"""Skill Drafter: three successful runs of the same workflow -> a SKILL.md draft, activated only after approval."""
import re
from collections import defaultdict

from office.config import ROOT
from office.tools import REGISTRY, S, tool
from office.tools import files as fs

SECRET = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\b(sk|gsk|ghp|xox[bp])[-_][\w-]{8,}|\+?\d[\d\s-]{7,}\d")
TOOL = re.compile(r"^(\w+)\(")


def _signature(steps):
    sig = []
    for s in sorted(steps, key=lambda s: s["ts"]):
        if s["kind"] == "tool" and (m := TOOL.match(s["detail"] or "")) and "→ error" not in s["detail"]:
            item = f"{s['agent']}:{m[1]}"
            if not sig or sig[-1] != item:
                sig.append(item)
    return tuple(sig)


SIG = re.compile(r"^signature: ((?:\w+:\w+)(?: > \w+:\w+)*)$", re.M)


def _render(sig: tuple, runs: int) -> tuple[str, str]:
    """The only way a SKILL.md is written: from the workflow signature, never from free text."""
    line = " > ".join(sig)
    name = re.sub(r"[^a-z0-9]+", "-", "-".join(x.split(":")[1] for x in sig).lower())[:48].strip("-")
    steps = "\n".join(f"{i}. {a.replace('_', ' ')} calls `{t}`" for i, (a, t) in ((n, x.split(":")) for n, x in enumerate(sig, 1)))
    return name, (f"---\nname: {name}\ndescription: Workflow that succeeded {runs} times: {line}.\nsignature: {line}\nstatus: draft\n---\n"
                  f"# {name}\n\nUse when a task needs the same steps:\n\n{steps}\n\n"
                  "Check each result before the next step. Irreversible tools still need approval.\n")


def _existing():
    out = set()
    for f in (ROOT / "skills").glob("*/SKILL.md"):
        if m := re.search(r"^signature: (.+)$", f.read_text(encoding="utf-8"), re.M):
            out.add(m[1].strip())
    return out


@tool("skill_candidates", "Find workflows that succeeded 3 times and draft SKILL.md files for those without a skill. Drafts are not active.", {}, [])
def skill_candidates(ctx):
    runs = defaultdict(list)
    for t in ctx.memory.tasks(300):
        if t["status"] == "done":
            sig = _signature(ctx.memory.steps(t["id"]))
            if sig:
                runs[sig].append(t["id"])
    have, drafts = _existing(), []
    folder = fs.OUT / "skill-drafts"
    for sig, ids in runs.items():
        line = " > ".join(sig)
        if len(ids) < 3 or line in have:
            continue
        name, body = _render(sig, len(ids))
        body = SECRET.sub("[removed]", body).replace("status: draft\n", f"status: draft\ntasks: {' '.join(map(str, ids[:5]))}\n", 1)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{name}.md").write_text(body, encoding="utf-8")
        drafts.append({"name": name, "runs": len(ids), "tasks": ids[:5], "signature": line, "preview": body})
    return {"drafts": drafts, "skipped_existing": sorted(have & {" > ".join(s) for s in runs})}


@tool("skill_activate", "Activate a reviewed skill draft by copying it to skills/<name>/SKILL.md.",
      {"name": S("draft name")}, ["name"], irreversible=True)
def skill_activate(ctx, name: str):
    if not re.fullmatch(r"[a-z0-9-]{2,48}", name):
        return "error: bad skill name"
    src = fs.OUT / "skill-drafts" / f"{name}.md"
    dst = ROOT / "skills" / name / "SKILL.md"
    if not src.is_file():
        return "error: no such draft"
    if dst.exists():
        return "error: a skill with this name exists; nothing changed"
    # the drafts folder is writable by agents, so the file is not copied: only its signature is read,
    # checked against known agents and tools, and the SKILL.md is rendered again from it
    m = SIG.search(src.read_text(encoding="utf-8"))
    sig = tuple(m[1].split(" > ")) if m else ()
    if not sig or any(a not in ctx.cfg.agents or t not in REGISTRY for a, t in (x.split(":") for x in sig)):
        return "error: draft signature is not a known workflow; nothing changed"
    rname, body = _render(sig, 3)
    if rname != name:
        return "error: draft name does not match its signature; nothing changed"
    dst.parent.mkdir(parents=True)
    dst.write_text(body.replace("status: draft", "status: active"), encoding="utf-8")
    return f"activated skills/{name}/SKILL.md"
