"""Content creator's own tools: Instagram caption checker."""
import re

from office.tools import S, tool


@tool("caption_check", "Check an Instagram caption: length <= 2200, hook line <= 125 chars, 5-10 hashtags, no duplicates.",
      {"caption": S("caption text"), "hashtags": S("hashtags, space separated")}, ["caption"])
def caption_check(ctx, caption: str, hashtags: str = ""):
    tags = re.findall(r"#\w+", f"{caption} {hashtags}")
    hook = caption.strip().splitlines()[0] if caption.strip() else ""
    issues = []
    if len(caption) > 2200: issues.append(f"caption too long ({len(caption)}/2200)")
    if len(hook) > 125: issues.append(f"hook line {len(hook)} chars; keep it <= 125 so it shows before 'more'")
    if not 5 <= len(tags) <= 10: issues.append(f"{len(tags)} hashtags; use 5-10 specific ones")
    if len(set(t.lower() for t in tags)) != len(tags): issues.append("duplicate hashtags")
    return {"chars": len(caption), "hook_chars": len(hook), "hashtags": len(tags), "issues": issues or ["ok"]}
