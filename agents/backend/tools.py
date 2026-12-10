"""Backend developer's own tools: run a sandbox project's tests (executes generated code → needs approval)."""
import subprocess
import sys

from office.tools.files import WORKSPACE
from office.tools import S, tool


@tool("run_tests", "Run pytest in a sandbox project under data/workspace (120 s limit). Executes code → needs approval.",
      {"project": S("project folder under data/workspace")}, ["project"], irreversible=True)
def run_tests(ctx, project: str):
    root = (WORKSPACE / project).resolve()
    if WORKSPACE.resolve() not in root.parents:
        return "error: project must be inside data/workspace"
    if not root.is_dir():
        return f"error: no project {project!r} in data/workspace"
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=root, capture_output=True, text=True, timeout=120)
    return f"{'error: ' if proc.returncode else ''}exit {proc.returncode}\n{proc.stdout[-3000:]}{proc.stderr[-1000:]}"
