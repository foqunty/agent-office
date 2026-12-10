"""File Organizer: plan by type and content hash, move after approval, undo with a change check."""
import hashlib
import json
import shutil
import time
from pathlib import Path

from office.tools import S, tool
from office.tools import files as fs

GROUPS = {"documents": {".pdf", ".doc", ".docx", ".odt", ".txt", ".md", ".rtf"}, "sheets": {".xls", ".xlsx", ".csv", ".ods"},
          "images": {".png", ".jpg", ".jpeg", ".gif", ".webp", ".heic", ".svg"}, "audio": {".mp3", ".wav", ".m4a", ".ogg"},
          "video": {".mp4", ".mov", ".mkv", ".webm"}, "archives": {".zip", ".tar", ".gz", ".7z", ".rar"},
          "code": {".py", ".js", ".ts", ".html", ".css", ".json", ".yaml", ".yml", ".sh"}}


def _group(p: Path) -> str:
    return next((g for g, ext in GROUPS.items() if p.suffix.lower() in ext), "other")


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def _folder(folder: str) -> Path:
    root = fs.safe_path(str(fs.WORKSPACE / folder) if not Path(folder).is_absolute() else folder, write=True)
    if not root.is_dir():
        raise ValueError(f"{folder} is not a folder under data/workspace")
    return root


def _inside(root: Path, rel: str) -> Path:
    """A plan file lives where fs_write can reach, so every path in it is checked again here."""
    p = (root / rel).resolve()
    if Path(rel).is_absolute() or ".." in Path(rel).parts or root.resolve() not in p.parents:
        raise ValueError(f"{rel} leaves the folder")
    return p


def _plan_file(plan_id: str) -> Path:
    if not plan_id.replace("-", "").isalnum():
        raise ValueError("bad plan id")
    return fs.OUT / "organize" / f"{plan_id}.json"


@tool("files_plan", "Group files in a data/workspace folder by type, find exact duplicates by SHA-256 and save a move plan. Moves nothing.",
      {"folder": S("folder under data/workspace, e.g. 'inbox'")}, ["folder"])
def files_plan(ctx, folder: str):
    try:
        root = _folder(folder)
    except (PermissionError, ValueError) as exc:
        return f"error: {exc}"
    # shortest name first, so "report.pdf" stays the original and "report (1).pdf" / "report-copy.pdf" count as copies
    files = sorted((p for p in root.iterdir() if p.is_file() and not p.name.startswith(".")), key=lambda p: (len(p.stem), p.name))
    seen, moves, groups = {}, [], {}
    for p in files:
        digest = _sha(p)
        if digest in seen:
            dst = root / "_duplicates" / p.name
            reason = f"exact duplicate of {seen[digest].name}"
        else:
            seen[digest] = p
            dst = root / _group(p) / p.name
            reason = f"type: {_group(p)}"
        groups.setdefault(_group(p), []).append(p.name)
        moves.append({"src": str(p.relative_to(root)), "dst": str(dst.relative_to(root)), "reason": reason, "sha256": digest,
                      "skip": "destination exists" if dst.exists() else ""})
    plan_id = time.strftime("%Y%m%d-%H%M%S")
    pf = _plan_file(plan_id)
    pf.parent.mkdir(parents=True, exist_ok=True)
    pf.write_text(json.dumps({"id": plan_id, "folder": str(root), "moves": moves}, indent=2))
    return {"plan_id": plan_id, "folder": str(root.relative_to(fs.WORKSPACE.resolve())), "groups": groups, "moves": moves,
            "duplicates": sum(1 for m in moves if m["reason"].startswith("exact")), "note": "Nothing moved yet."}


@tool("files_apply", "Apply a saved move plan: moves only the listed files, never overwrites, keeps a journal for undo.",
      {"plan_id": S("id from files_plan")}, ["plan_id"], irreversible=True)
def files_apply(ctx, plan_id: str):
    try:
        plan = json.loads(_plan_file(plan_id).read_text())
        root = _folder(plan["folder"])
    except (OSError, ValueError, PermissionError) as exc:
        return f"error: {exc}"
    journal, report = [], []
    for m in plan["moves"]:
        try:
            src, dst = _inside(root, m["src"]), _inside(root, m["dst"])
        except ValueError as exc:
            report.append(f"refused: {exc}"); continue
        if not src.is_file() or _sha(src) != m["sha256"]:
            report.append(f"skipped {m['src']}: changed or gone since the plan"); continue
        if dst.exists():
            report.append(f"skipped {m['src']}: {m['dst']} already exists"); continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        journal.append({"src": m["src"], "dst": m["dst"], "sha256": m["sha256"]})
        report.append(f"moved {m['src']} -> {m['dst']}")
    _plan_file(plan_id).with_suffix(".journal.json").write_text(json.dumps(journal, indent=2))
    return {"moved": len(journal), "report": report}


@tool("files_undo", "Undo an applied plan: moves files back unless they changed after the move or the old place is taken.",
      {"plan_id": S("id from files_plan")}, ["plan_id"], irreversible=True)
def files_undo(ctx, plan_id: str):
    try:
        plan = json.loads(_plan_file(plan_id).read_text())
        root = _folder(plan["folder"])
        journal = json.loads(_plan_file(plan_id).with_suffix(".journal.json").read_text())
    except (OSError, ValueError, PermissionError) as exc:
        return f"error: {exc}"
    back, report = 0, []
    for j in reversed(journal):
        try:
            src, dst = _inside(root, j["src"]), _inside(root, j["dst"])
        except ValueError as exc:
            report.append(f"refused: {exc}"); continue
        if not dst.is_file() or _sha(dst) != j["sha256"]:
            report.append(f"kept {j['dst']}: it changed after the move"); continue
        if src.exists():
            report.append(f"kept {j['dst']}: {j['src']} exists again"); continue
        shutil.move(str(dst), str(src)); back += 1
        report.append(f"restored {j['src']}")
    return {"restored": back, "report": report}
