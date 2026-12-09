"""Change Impact Analyst: find text files that still carry an old value."""
import re

from office.tools import S, tool
from office.tools.files import read_roots, safe_path

TEXT = {".md", ".txt", ".json", ".csv", ".html", ".yaml", ".yml", ".ics", ".eml"}


@tool("impact_scan", "Find lines in readable files that still contain an old value; propose the new line.",
      {"old": S("the old value, e.g. '3 days'"), "new": S("the new value, e.g. '5 days'")}, ["old"], untrusted=True)
def impact_scan(ctx, old: str, new: str = ""):
    old = old.strip()
    if len(old) < 2:
        return "error: give an old value of at least 2 characters"
    # '3 days' also matches '3days' and '3-day'; whole words only, so '13 days' does not match
    pat = re.compile(r"(?<![\w])" + r"[\s-]?".join(map(re.escape, old.split())) + r"(?![\w])", re.I)
    hits = []
    for root in read_roots():
        for f in sorted(root.rglob("*")):
            if f.suffix.lower() not in TEXT or not f.is_file() or f.stat().st_size > 500_000 or "/out/" in str(f):
                continue
            try:
                f = safe_path(str(f))  # same sandbox as fs_read: no symlink escapes, no secret files
            except (PermissionError, ValueError):
                continue
            for n, line in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                if pat.search(line):
                    hits.append({"file": str(f.relative_to(root.resolve().parent)) if root.resolve() in f.parents else f.name, "line": n, "now": line.strip()[:200],
                                 "proposed": pat.sub(new, line).strip()[:200] if new else ""})
                    if len(hits) >= 100:
                        return {"hits": hits, "truncated": True}
    return {"hits": hits, "count": len(hits)}
