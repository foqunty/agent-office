"""Frontend developer's own tools: static HTML checks (accessibility / mobile basics)."""
import re

from office.tools.files import WORKSPACE
from office.tools import S, tool


@tool("html_check", "Static checks for HTML files of a sandbox project: lang, viewport, img alt, labels, title.",
      {"project": S("project folder under data/workspace")}, ["project"])
def html_check(ctx, project: str):
    root = (WORKSPACE / project).resolve()
    if WORKSPACE.resolve() not in root.parents:
        return "error: project must be inside data/workspace"
    if not root.is_dir():
        return f"error: no project {project!r} in data/workspace"
    report = {}
    for f in root.rglob("*.html"):
        h = f.read_text(encoding="utf-8", errors="ignore")
        issues = []
        if not re.search(r"<html[^>]*\blang=", h): issues.append("missing <html lang>")
        if "viewport" not in h: issues.append("missing viewport meta (mobile)")
        if "<title>" not in h: issues.append("missing <title>")
        issues += [f"img without alt: {m[:60]}" for m in re.findall(r"<img(?![^>]*\balt=)[^>]*>", h)]
        if re.search(r"<input(?![^>]*(aria-label|id=))", h): issues.append("input without label/aria-label")
        report[str(f.relative_to(root))] = issues or ["ok"]
    return report or f"error: no html files in {project!r}"
