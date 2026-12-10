"""Sandboxed filesystem access. Reads: data/ + OFFICE_FS_ROOTS. Writes: data/workspace and data/out only."""
from __future__ import annotations

import os
from pathlib import Path

from ..config import OUT_DIR, ROOT
from . import S, tool

WORKSPACE = ROOT / "data" / "workspace"
OUT = OUT_DIR


def read_roots() -> list[Path]:
    roots = [ROOT / "data"]
    for p in (os.environ.get("OFFICE_FS_ROOTS") or "").split(os.pathsep):
        if p.strip():
            roots.append(Path(p.strip()).expanduser().resolve())
    return roots


def safe_path(path: str, write: bool = False) -> Path:
    p = Path(path).expanduser()
    p = (p if p.is_absolute() else ROOT / p).resolve()
    allowed = [WORKSPACE.resolve(), OUT.resolve()] if write else [r.resolve() for r in read_roots()]
    if not any(p == r or r in p.parents for r in allowed):
        raise PermissionError(f"{path} is outside the allowed folders ({', '.join(map(str, allowed))})")
    if p.name.startswith(".env"):
        raise PermissionError("secrets files are never readable by agents")
    return p


@tool("fs_list", "List files in an allowed folder.", {"path": S("folder, e.g. data/demo")}, ["path"])
def fs_list(ctx, path: str):
    p = safe_path(path)
    items = sorted(p.iterdir())[:200]
    return [f"{'[d]' if i.is_dir() else '   '} {i.relative_to(p)}" for i in items]


@tool("fs_read", "Read a text file from an allowed folder (max 20k chars).", {"path": S("file path")},
      ["path"], untrusted=True)
def fs_read(ctx, path: str):
    return safe_path(path).read_text(encoding="utf-8", errors="ignore")[:20000]


@tool("fs_write", "Write a text file inside data/workspace or data/out.",
      {"path": S("file path under data/workspace or data/out"), "content": S("file content")},
      ["path", "content"])
def fs_write(ctx, path: str, content: str):
    p = safe_path(path, write=True)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"wrote {len(content)} chars to {os.path.relpath(p, ROOT)}"
