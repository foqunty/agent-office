"""Computer Agent: reads anywhere under the user's home folder; every change waits for approval."""
import fnmatch
import os
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

from office.config import ROOT
from office.tools import S, tool

# never readable or changeable, whatever the path says
SECRET_DIRS = {".ssh", ".gnupg", ".aws", ".azure", ".kube", ".docker", "keychains", ".password-store", "cookies", ".config", ".local"}
SECRET_FILES = (".env", "id_rsa", "id_ed25519", "credentials", ".netrc", ".npmrc", ".pypirc")
SECRET_EXT = {".pem", ".key", ".p12", ".pfx", ".keychain-db", ".kdbx"}
BROWSER_DIRS = ("library/application support/google", "library/application support/firefox", "library/safari",
                "library/keychains", "library/cookies", ".mozilla")


def root() -> Path:
    """Demo, mock and public modes see only the synthetic data; real use sees the home folder (or OFFICE_PC_ROOT)."""
    if any(os.environ.get(k) == "1" for k in ("OFFICE_DEMO", "OFFICE_MOCK", "OFFICE_PUBLIC_DEMO")) and not os.environ.get("OFFICE_PC_ROOT"):
        return (ROOT / "data" / "demo").resolve()
    return Path(os.environ.get("OFFICE_PC_ROOT") or Path.home()).expanduser().resolve()


def _secret(p: Path) -> bool:
    """Case-insensitive, because macOS and Windows file systems are: '.SSH' is '.ssh'."""
    rel = (p.relative_to(root()).as_posix() if p != root() else "").casefold()
    name = p.name.casefold()
    return (any(part.casefold() in SECRET_DIRS for part in p.parts) or name.startswith(SECRET_FILES) or p.suffix.casefold() in SECRET_EXT
            or any(rel.startswith(b) for b in BROWSER_DIRS))


def safe(path: str) -> Path:
    r = root()
    p = Path(path).expanduser()
    p = (p if p.is_absolute() else r / p).resolve()
    if p != r and r not in p.parents:
        raise PermissionError(f"{path} is outside {r}")
    if _secret(p):
        raise PermissionError(f"{path} holds secrets; the Computer Agent never touches it")
    return p


def _short(p: Path) -> str:
    return str(p.relative_to(root())) if p != root() else "."


def _err(exc: Exception) -> str:
    return f"error: {exc}"


@tool("pc_list", "List a folder on this computer: name, size, last change. Reads only.",
      {"path": S("folder, relative to home, e.g. 'Downloads'; '.' for home")}, ["path"])
def pc_list(ctx, path: str = "."):
    try:
        p = safe(path)
        items = sorted((i for i in p.iterdir() if not _secret(i)), key=lambda i: i.name.lower())[:200]
    except (OSError, PermissionError) as exc:
        return _err(exc)
    return [{"name": i.name + ("/" if i.is_dir() else ""), "bytes": i.stat().st_size if i.is_file() else None,
             "changed": time.strftime("%Y-%m-%d %H:%M", time.localtime(i.stat().st_mtime))} for i in items]


@tool("pc_find", "Find files by name pattern under a folder (at most 100 hits, 6 levels deep). Reads only.",
      {"pattern": S("name pattern, e.g. '*cv*.pdf'"), "path": S("folder to search, default home")}, ["pattern"])
def pc_find(ctx, pattern: str, path: str = "."):
    try:
        base = safe(path)
    except PermissionError as exc:
        return _err(exc)
    hits, depth0 = [], len(base.parts)
    for dirpath, dirs, names in os.walk(base):
        d = Path(dirpath)
        dirs[:] = [x for x in dirs if not x.startswith(".") and not _secret(d / x) and len(d.parts) - depth0 < 6]
        for n in names:
            if fnmatch.fnmatch(n.lower(), pattern.lower()) and not _secret(d / n):
                f = d / n
                hits.append({"path": _short(f), "bytes": f.stat().st_size})
                if len(hits) >= 100:
                    return hits
    return hits


@tool("pc_read", "Read a text file on this computer (max 20k chars). Reads only.", {"path": S("file path")}, ["path"], untrusted=True)
def pc_read(ctx, path: str):
    try:
        return safe(path).read_text(encoding="utf-8", errors="ignore")[:20000]
    except (OSError, PermissionError) as exc:
        return _err(exc)


@tool("pc_disk", "Disk space (total, used, free) and the 10 largest files in a folder. Reads only.",
      {"path": S("folder for the largest-file list, default Downloads")}, [])
def pc_disk(ctx, path: str = "Downloads"):
    u = shutil.disk_usage(root())
    out = {"total_gb": round(u.total / 1e9, 1), "used_gb": round(u.used / 1e9, 1), "free_gb": round(u.free / 1e9, 1)}
    try:
        base = safe(path)
        files = [f for f in base.rglob("*") if f.is_file() and not _secret(f)][:5000]
        out["largest"] = [{"path": _short(f), "mb": round(f.stat().st_size / 1e6, 1)}
                          for f in sorted(files, key=lambda f: f.stat().st_size, reverse=True)[:10]]
    except (OSError, PermissionError) as exc:
        out["largest"] = _err(exc)
    return out


@tool("pc_write", "Write a text file on this computer. Never overwrites unless overwrite is true. Needs approval.",
      {"path": S("file path"), "content": S("file content"), "overwrite": S("replace an existing file", "boolean")},
      ["path", "content"], irreversible=True)
def pc_write(ctx, path: str, content: str, overwrite: bool = False):
    try:
        p = safe(path)
        if p.exists() and not overwrite:
            return f"error: {_short(p)} exists; ask again with overwrite"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    except (OSError, PermissionError) as exc:
        return _err(exc)
    return f"wrote {_short(p)} ({len(content)} chars)"


@tool("pc_move", "Move or rename a file or folder; never overwrites. Needs approval.",
      {"src": S("from"), "dst": S("to")}, ["src", "dst"], irreversible=True)
def pc_move(ctx, src: str, dst: str):
    try:
        a, b = safe(src), safe(dst)
        if b.is_dir():
            b = safe(str(b / a.name))
        if b.exists():
            return f"error: {_short(b)} already exists"
        b.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(a), str(b))
    except (OSError, PermissionError) as exc:
        return _err(exc)
    return f"moved {_short(a)} -> {_short(b)}"


def trash_dir() -> Path:
    """Outside data/, so no other agent's file tools can read what was trashed; only the owner can open it."""
    d = Path(os.environ.get("OFFICE_PC_TRASH") or Path.home() / ".agent-office-trash")
    d.mkdir(mode=0o700, parents=True, exist_ok=True)
    return d


@tool("pc_trash", "Move a file or folder to the office trash (~/.agent-office-trash), where it can be restored. Needs approval.",
      {"path": S("file or folder")}, ["path"], irreversible=True)
def pc_trash(ctx, path: str):
    try:
        p = safe(path)
        if p == root():
            return "error: refusing to trash the whole home folder"
        dst = trash_dir() / f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}-{time.monotonic_ns()}" / p.name
        dst.parent.mkdir(mode=0o700, parents=True)
        shutil.move(str(p), str(dst))
    except (OSError, PermissionError) as exc:
        return _err(exc)
    return f"moved {_short(p)} to the trash at {dst}; move it back to restore"


@tool("pc_run", "Run one command (no shell, no pipes) in a folder, 60 s limit; returns exit code and output. Needs approval.",
      {"command": S("e.g. 'ls -la' or 'python3 script.py'"), "cwd": S("folder, default home")}, ["command"], irreversible=True)
def pc_run(ctx, command: str, cwd: str = "."):
    try:
        args, where = shlex.split(command), safe(cwd)
        r = subprocess.run(args, cwd=where, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return "error: stopped after 60 seconds"
    except (OSError, ValueError, PermissionError) as exc:
        return _err(exc)
    return {"exit": r.returncode, "stdout": r.stdout[-8000:], "stderr": r.stderr[-4000:]}


@tool("pc_open", "Open a file, folder or app with the system's default program. Needs approval.",
      {"target": S("file or folder path, or an app name such as 'Calculator'")}, ["target"], irreversible=True)
def pc_open(ctx, target: str):
    try:
        if sys.platform == "darwin":
            p = Path(target).expanduser()
            args = ["open", str(safe(target))] if (p.is_absolute() or (root() / target).exists()) else ["open", "-a", target]
        elif sys.platform.startswith("win"):  # os.startfile, never cmd.exe: a path with & or | must not become a command
            f = safe(target)
            if not f.exists():
                return "error: not found"
            os.startfile(str(f))
            return "opened"
        else:
            args = ["xdg-open", str(safe(target))]
        r = subprocess.run(args, capture_output=True, text=True, timeout=15)
    except (OSError, PermissionError, subprocess.TimeoutExpired) as exc:
        return _err(exc)
    return "opened" if r.returncode == 0 else f"error: {r.stderr.strip()[:300]}"
