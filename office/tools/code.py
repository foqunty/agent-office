"""Local code tools: scan a repo, check commit rules, and write code through a coding CLI in a sandbox."""
from __future__ import annotations

import collections
import datetime as dt
import re
import subprocess
from pathlib import Path

from ..config import ROOT
from . import S, tool
from .files import WORKSPACE, read_roots

SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".next"}
SECRET = re.compile(r"(sk-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{30,}|gsk_[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{30,}|"
                    r"hf_[A-Za-z0-9]{30,}|-----BEGIN (RSA |EC )?PRIVATE KEY-----)")


def _repo(path: str) -> Path:
    p = Path(path).expanduser()
    p = (p if p.is_absolute() else ROOT / p).resolve()
    allowed = [r.resolve() for r in read_roots()] + [WORKSPACE.resolve(), ROOT.resolve()]
    if not any(p == r or r in p.parents for r in allowed):
        raise PermissionError(f"{path} is not in an allowed folder (set OFFICE_FS_ROOTS)")
    return p


def _files(root: Path):
    for f in root.rglob("*"):
        if f.is_file() and not any(part in SKIP for part in f.relative_to(root).parts):
            yield f


@tool("repo_scan", "Scan a local repo: languages, lines, tests, CI, README sections, license, leaked keys.",
      {"path": S("repo folder")}, ["path"])
def repo_scan(ctx, path: str):
    root = _repo(path)
    langs, lines, secrets = collections.Counter(), 0, []
    for f in _files(root):
        langs[f.suffix or f.name] += 1
        if f.stat().st_size < 400_000 and f.suffix in {".py", ".js", ".ts", ".tsx", ".jsx", ".md", ".yaml", ".yml",
                                                      ".json", ".html", ".css", ".swift", ".kt", ".go", ".rs", ".env"}:
            text = f.read_text(encoding="utf-8", errors="ignore")
            lines += text.count("\n")
            if SECRET.search(text):
                secrets.append(str(f.relative_to(root)))
    readme = next((f for f in root.glob("README*")), None)
    sections = re.findall(r"^#+\s+(.+)$", readme.read_text(errors="ignore"), re.M)[:30] if readme else []
    return {
        "repo": root.name, "top_extensions": langs.most_common(10), "lines": lines,
        "has_tests": any(root.glob("test*")) or any(root.rglob("test_*.py")) or any(root.rglob("*.test.*")),
        "has_ci": (root / ".github" / "workflows").exists(), "has_license": any(root.glob("LICENSE*")),
        "has_gitignore": (root / ".gitignore").exists(), "has_env_example": (root / ".env.example").exists(),
        "readme_sections": sections, "possible_leaked_keys_in": secrets,
    }


@tool("commit_rules", "Check NEXA commit rules for a repo: >=6 commits, >=3 different days, none between 00-06.",
      {"path": S("repo folder"), "since": S("YYYY-MM-DD start of the week")}, ["path"])
def commit_rules(ctx, path: str, since: str = ""):
    root = _repo(path)
    args = ["git", "-C", str(root), "log", "--pretty=%H|%ad|%s", "--date=iso-local"]
    if since:
        args.append(f"--since={since}")
    proc = subprocess.run(args, capture_output=True, text=True)
    if proc.returncode != 0:
        return f"not a git repo or no commits: {proc.stderr.strip()[:200]}"
    commits = [line.split("|", 2) for line in proc.stdout.strip().splitlines() if line]
    days, night = set(), []
    for _, date, msg in commits:
        t = dt.datetime.fromisoformat(date.strip())
        days.add(t.date().isoformat())
        if 0 <= t.hour < 6:
            night.append(f"{t:%Y-%m-%d %H:%M} {msg[:60]}")
    return {"commits": len(commits), "distinct_days": sorted(days), "night_commits": night,
            "ok_6_commits": len(commits) >= 6, "ok_3_days": len(days) >= 3, "ok_no_night": not night}


@tool("write_code", "Write or change code in a sandbox project under data/workspace using the agent's coding model "
      "(Codex / Gemini / Claude CLI). Returns the summary and changed files.",
      {"project": S("project folder name under data/workspace"), "instructions": S("precise coding task")},
      ["project", "instructions"])
def write_code(ctx, project: str, instructions: str):
    safe = re.sub(r"[^A-Za-z0-9_.-]", "-", project).strip("-") or "project"
    workdir = WORKSPACE / safe
    workdir.mkdir(parents=True, exist_ok=True)
    before = {f: f.stat().st_mtime for f in _files(workdir)}
    spec = ctx.cfg.agents[ctx.agent]
    prompt = [{"role": "system", "content": spec.prompt},
              {"role": "user", "content": f"Work only inside this folder. Task:\n{instructions}\n"
                                          "At the end, list the files you changed and how to run them."}]
    res = ctx.router.complete(spec.chain, prompt, cli_workdir=str(workdir), cli_write=True, timeout=900,
                              private=spec.private)
    ctx.memory.step(ctx.task_id, ctx.agent, "llm", f"write_code → {res.model}", res.model,
                    res.tokens_in, res.tokens_out, res.cost, res.latency)
    changed = [str(f.relative_to(workdir)) for f in _files(workdir) if before.get(f) != f.stat().st_mtime]
    note = "" if res.model.split("/")[0] in {"codex", "antigravity", "claude_cli"} else \
        "\n(Note: an API model answered, so no files were written automatically — code is in the text.)"
    return f"model: {res.model}\nchanged files: {changed}\n\n{res.text[:6000]}{note}"
