"""Instagram team tools: trend feed, post drafts, local video editing (ffmpeg) and approved publishing.

Instagram has no public "viral videos" API, so trends come from (1) links/notes the user drops into
data/trends/*.json|txt, (2) the Graph API hashtag search when INSTAGRAM_* is configured, (3) the demo file.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from ..config import ROOT
from . import S, tool
from .web import http_json

DEMO_TRENDS = ROOT / "data" / "demo" / "trends.json"
USER_TRENDS = ROOT / "data" / "trends"
POSTS = ROOT / "data" / "out" / "instagram"
GRAPH = "https://graph.facebook.com/v21.0"


@tool("trends_fetch", "Get the current Instagram trend feed (viral reels, sounds, formats).",
      {"hashtag": S("optional hashtag to search via Graph API")}, untrusted=True)
def trends_fetch(ctx, hashtag: str = ""):
    token, biz = os.environ.get("INSTAGRAM_ACCESS_TOKEN"), os.environ.get("INSTAGRAM_BUSINESS_ID")
    if hashtag and token and biz:
        hid = http_json(f"{GRAPH}/ig_hashtag_search", params={"user_id": biz, "q": hashtag.strip("#"),
                                                             "access_token": token})["data"][0]["id"]
        top = http_json(f"{GRAPH}/{hid}/top_media", params={
            "user_id": biz, "fields": "caption,media_type,like_count,comments_count,permalink", "access_token": token})
        return {"source": "graph_api", "hashtag": hashtag, "items": top.get("data", [])[:15]}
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
    pid = time.strftime("%Y%m%d-%H%M%S")
    folder = POSTS / pid
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "post.json").write_text(json.dumps(
        {"id": pid, "caption": caption, "hashtags": hashtags, "media": media, "notes": notes,
         "by": ctx.agent, "status": "draft"}, ensure_ascii=False, indent=1), encoding="utf-8")
    return f"draft {pid} saved in {folder.relative_to(ROOT)}"


@tool("ig_list_drafts", "List Instagram drafts.")
def ig_list_drafts(ctx):
    if not POSTS.exists():
        return "no drafts"
    return [json.loads((d / "post.json").read_text()) for d in sorted(POSTS.iterdir()) if (d / "post.json").exists()]


@tool("video_edit", "Edit a video locally with ffmpeg: trim, crop to 9:16 for Reels, burn a caption.",
      {"input": S("video path"), "start": S("start seconds", "number"), "duration": S("seconds", "number"),
       "caption": S("text to burn on the video"), "output": S("output file name")}, ["input"])
def video_edit(ctx, input: str, start: float = 0, duration: float = 15, caption: str = "", output: str = ""):
    from .files import safe_path
    if ":" in input.split("/")[0] or "://" in input:
        return "error: input must be a local file path (no URLs or ffmpeg protocols)"
    src = safe_path(input)  # only inside the agent read roots (data/ by default)
    renders = (POSTS / "renders").resolve()
    name = Path(output).name if output else f"reel-{int(time.time())}.mp4"
    if not name or name.startswith("."):
        return "error: invalid output file name"
    out = (renders / name).with_suffix(".mp4")
    if out.parent != renders:
        return "error: output must stay in the renders folder"
    if not shutil.which("ffmpeg"):
        return "ffmpeg is not installed (brew install ffmpeg). Edit plan saved only."
    out.parent.mkdir(parents=True, exist_ok=True)
    vf = "crop=ih*9/16:ih,scale=1080:1920"
    if caption:
        safe = caption.replace("'", "").replace(":", " ")[:80]
        vf += f",drawtext=text='{safe}':fontcolor=white:fontsize=64:box=1:boxcolor=black@0.5:x=(w-tw)/2:y=h*0.8"
    cmd = ["ffmpeg", "-y", "-ss", str(start), "-t", str(duration), "-protocol_whitelist", "file", "-i", str(src), "-vf", vf, "-c:a", "copy", str(out)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return f"rendered {out.relative_to(ROOT)}" if proc.returncode == 0 else f"ffmpeg failed: {proc.stderr[-300:]}"


@tool("ig_publish", "Publish a draft to Instagram. IRREVERSIBLE (public): requires human approval.",
      {"draft_id": S("draft id"), "media_url": S("public https URL of the image/video")}, ["draft_id"],
      irreversible=True)
def ig_publish(ctx, draft_id: str, media_url: str = ""):
    post_file = POSTS / draft_id / "post.json"
    post = json.loads(post_file.read_text(encoding="utf-8"))
    token, biz = os.environ.get("INSTAGRAM_ACCESS_TOKEN"), os.environ.get("INSTAGRAM_BUSINESS_ID")
    caption = f"{post['caption']}\n\n{post.get('hashtags', '')}".strip()
    if token and biz and media_url:
        import urllib.parse
        import urllib.request
        is_video = media_url.lower().endswith((".mp4", ".mov"))
        data = {"caption": caption, "access_token": token,
                **({"media_type": "REELS", "video_url": media_url} if is_video else {"image_url": media_url})}
        req = urllib.request.Request(f"{GRAPH}/{biz}/media", data=urllib.parse.urlencode(data).encode())
        cid = json.loads(urllib.request.urlopen(req, timeout=60).read())["id"]
        req = urllib.request.Request(f"{GRAPH}/{biz}/media_publish",
                                     data=urllib.parse.urlencode({"creation_id": cid, "access_token": token}).encode())
        pub = json.loads(urllib.request.urlopen(req, timeout=60).read())
        post["status"], post["ig_id"] = "published", pub.get("id")
        result = f"published to Instagram, id {pub.get('id')}"
    else:
        post["status"] = "published (demo — no Instagram credentials or media_url)"
        result = post["status"]
    post_file.write_text(json.dumps(post, ensure_ascii=False, indent=1), encoding="utf-8")
    return result
