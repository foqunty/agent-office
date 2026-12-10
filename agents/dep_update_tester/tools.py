"""Dependency Update Tester: same tests on two temporary copies, before and after one pinned update."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from office.tools import S, tool
from office.tools import files as fs

RESULT = re.compile(r"^(test\w+) \(([\w.]+)\)\S* \.\.\. (ok|FAIL|ERROR|skipped.*)$", re.M)


def _pins(req: Path) -> dict:
    out = {}
    for line in req.read_text().splitlines():
        if "==" in line and not line.strip().startswith("#"):
            k, v = line.split("==", 1)
            out[k.strip().lower()] = v.strip()
    return out


def _run(copy: Path, pins: dict, live: bool) -> tuple[dict, str]:
    paths = []
    for pkg, ver in pins.items():
        vendored = copy / "vendor" / f"{pkg}-{ver}"
        if vendored.is_dir():
            paths.append(str(vendored))
        elif live:  # shortcut: downloads into the throwaway copy only, never the project's environment
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--target", str(copy / "_site"), f"{pkg}=={ver}"],
                           capture_output=True, text=True, timeout=300)
            paths.append(str(copy / "_site"))
        else:
            return {}, f"{pkg}=={ver} is not in vendor/ (offline run); start a live run to download it"
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(paths), "PYTHONDONTWRITEBYTECODE": "1"}
    proc = subprocess.run([sys.executable, "-m", "unittest", "discover", "-v", "-s", "tests"], cwd=copy, env=env,
                          capture_output=True, text=True, timeout=120)
    found = {cls if cls.endswith("." + name) else f"{cls}.{name}": st.split()[0] for name, cls, st in RESULT.findall(proc.stderr)}  # 3.11 vs 3.12+ formats
    return found, proc.stderr


@tool("dep_compare", "Copy a data/workspace (or data/demo) project twice, pin one package to a new version in the second copy, run the same tests in both and compare. Executes code -> needs approval.",
      {"project": S("project folder, e.g. 'depproject'"), "package": S("package name"), "new_version": S("version to try"),
       "live": S("download missing versions (separate, explicit run)", "boolean")}, ["project", "package", "new_version"], irreversible=True)
def dep_compare(ctx, project: str, package: str, new_version: str, live: bool = False):
    src = next((r / project for r in (fs.WORKSPACE, fs.ROOT / "data" / "demo") if (r / project / "requirements.txt").is_file()), None)
    if src is None or not re.fullmatch(r"[\w.-]+", project + package + new_version):
        return "error: project must be a folder with requirements.txt under data/workspace or data/demo"
    with tempfile.TemporaryDirectory(prefix="dep-") as tmp:
        before, after = Path(tmp) / "before", Path(tmp) / "after"
        shutil.copytree(src, before); shutil.copytree(src, after)
        pins = _pins(before / "requirements.txt")
        old = pins.get(package.lower())
        if old is None:
            return f"error: {package} is not pinned in requirements.txt"
        new_pins = {**pins, package.lower(): new_version}
        (after / "requirements.txt").write_text("".join(f"{k}=={v}\n" for k, v in new_pins.items()))
        b, b_log = _run(before, pins, live)
        a, a_log = _run(after, new_pins, live)
    if not b or not a:
        return f"error: could not run tests. before: {b_log[-300:] if not b else 'ok'} after: {a_log[-300:] if not a else 'ok'}"
    broken = sorted(t for t, st in a.items() if st != "ok" and b.get(t) == "ok")
    first = {t: next((l.strip() for l in a_log.split(t.rsplit(".", 1)[-1], 2)[-1].splitlines() if "Error" in l), "") for t in broken}
    return {"package": package, "from": old, "to": new_version,
            "before": {"passed": sum(v == "ok" for v in b.values()), "total": len(b)},
            "after": {"passed": sum(v == "ok" for v in a.values()), "total": len(a)},
            "newly_broken": [{"test": t, "error": first[t]} for t in broken],
            "fixed": sorted(t for t, st in a.items() if st == "ok" and b.get(t) not in (None, "ok"))}
