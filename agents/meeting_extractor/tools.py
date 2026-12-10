"""Meeting Action Extractor: rules, not guesses. Each item keeps its source sentence; gaps are marked."""
import json
import re
import time

from office.tools import S, tool
from office.tools import files as fs

DECISION = re.compile(r"^\s*(?:[-*]\s*)?(?:decision|decided|karar(?: verildi)?|kararlaştırıldı)\s*[:\-]?\s*(.+)", re.I)
ACTION = re.compile(r"^\s*(?:[-*]\s*)?(?:\[ \]|todo|action|aksiyon|yapılacak)\s*[:\-]?\s*(.+)", re.I)
OWNER = re.compile(r"@(\w+)|^(\w+)\s*:|^(\w+)\s+(?:will|yapacak|hazırlayacak|gönderecek)\b", re.I)
DUE = re.compile(r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}[./]\d{1,2}(?:[./]\d{2,4})?|monday|tuesday|wednesday|thursday|friday|"
                 r"pazartesi|salı|çarşamba|perşembe|cuma|tomorrow|yarın|next week|haftaya)\b", re.I)


@tool("meeting_extract", "Extract decisions and action items (source sentence, owner, due, missing fields) from a notes file; write task drafts and a Markdown report for review.",
      {"path": S("notes file under data/ or data/workspace")}, ["path"], untrusted=True)
def meeting_extract(ctx, path: str):
    try:
        src = fs.safe_path(path)
        text = src.read_text(encoding="utf-8")
    except (OSError, PermissionError, ValueError) as exc:
        return f"error: {exc}"
    decisions, actions = [], []
    for line in text.splitlines():
        if m := DECISION.match(line):
            decisions.append({"text": m[1].strip(), "source": line.strip()})
        elif (m := ACTION.match(line)) or re.search(r"\b(will|yapacak|hazırlayacak|gönderecek)\b", line, re.I):
            body = (m[1] if m else line.lstrip("-* ")).strip()
            o, d = OWNER.search(body), DUE.search(body)
            owner = next((g for g in (o.groups() if o else ()) if g), None)
            item = {"title": re.sub(r"^@?\w+\s*:\s*", "", body)[:120], "owner": owner, "due": d[1] if d else None, "source": line.strip()}
            item["missing"] = [k for k in ("owner", "due") if not item[k]]
            actions.append(item)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = fs.OUT / "meetings"
    out.mkdir(parents=True, exist_ok=True)
    md = [f"# Meeting actions: {src.name}", "", "## Decisions"] + [f"- {d['text']}" for d in decisions] + ["", "## Actions"]
    md += [f"- [ ] {a['title']} | owner: {a['owner'] or 'MISSING'} | due: {a['due'] or 'MISSING'}\n  > {a['source']}" for a in actions]
    (out / f"{stamp}-actions.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (out / f"{stamp}-task-drafts.json").write_text(json.dumps({"status": "draft, not created anywhere", "tasks": actions}, ensure_ascii=False, indent=2))
    return {"decisions": decisions, "actions": actions, "report": f"{out.name}/{stamp}-actions.md", "created_outside": 0}
