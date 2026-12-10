"""Instagram team tools: trend feed and post drafts.

Instagram has no public "viral videos" API, so trends come from (1) links/notes the user drops into
data/trends/*.json|txt, (2) the demo file. Video editing and publishing are left out for now (no Instagram API
connection); the drafts are ready to post by hand.
"""
from __future__ import annotations

import os
import json
import time
from pathlib import Path

from ..config import OUT_DIR, ROOT
from . import S, tool

DEMO_TRENDS = ROOT / "data" / "demo" / "trends.json"
USER_TRENDS = ROOT / "data" / "trends"
POSTS = OUT_DIR / "instagram"


@tool("trends_fetch", "Get the current Instagram trend feed (viral reels, sounds, formats).",
      untrusted=True)
def trends_fetch(ctx):
    items = []
    if USER_TRENDS.exists():
        for f in sorted(USER_TRENDS.iterdir()):
            if f.suffix == ".json":
                items += json.loads(f.read_text(encoding="utf-8"))
            elif f.suffix == ".txt":
                items += [{"link": line.strip()} for line in f.read_text().splitlines() if line.strip()]
    if not items and DEMO_TRENDS.exists():
        return {"source": "demo (synthetic)", "items": json.loads(DEMO_TRENDS.read_text(encoding="utf-8"))}
    return {"source": "user links", "items": items}


@tool("ig_draft_post", "Save an Instagram post draft (caption, hashtags, media path, edit notes).",
      {"caption": S("caption text"), "hashtags": S("space separated hashtags"),
       "media": S("optional media file path"), "notes": S("edit / visual notes")}, ["caption"])
def ig_draft_post(ctx, caption: str, hashtags: str = "", media: str = "", notes: str = ""):
    POSTS.mkdir(parents=True, exist_ok=True)
    base = pid = time.strftime("%Y%m%d-%H%M%S")
    for n in range(2, 1000):  # two drafts in the same second each get their own folder
        try:
            (POSTS / pid).mkdir()
            break
        except FileExistsError:
            pid = f"{base}-{n}"
    folder = POSTS / pid
    (folder / "post.json").write_text(json.dumps(
        {"id": pid, "caption": caption, "hashtags": hashtags, "media": media, "notes": notes,
         "by": ctx.agent, "status": "draft"}, ensure_ascii=False, indent=1), encoding="utf-8")
    return f"draft {pid} saved in {os.path.relpath(folder, ROOT)}"


@tool("ig_list_drafts", "List Instagram drafts.")
def ig_list_drafts(ctx):
    if not POSTS.exists():
        return "no drafts"
    return [json.loads((d / "post.json").read_text()) for d in sorted(POSTS.iterdir()) if (d / "post.json").exists()]
