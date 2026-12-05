---
name: instagram-edit
description: Reels/post production playbook — hook, pacing, 9:16 edit, captions, hashtags, approval before publishing.
---
# Instagram edit skill

## Format rules
- Reels: 9:16, 1080×1920, 7–30 s. Hook in the first 1.5 s (text on screen + motion).
- A cut every 1–3 s; burn-in captions (most people watch muted); end with a clear CTA.
- Carousel: 1080×1350, slide 1 = promise, last slide = CTA.

## Pipeline
1. Trend watcher report → choose format, hook pattern, length, sound.
2. Content creator → caption (first line = hook), 5–10 specific hashtags, shot list.
3. Editor → `video_edit(input, start, duration, caption)` for a 9:16 render.
4. Quality check: spelling, no false claims, no personal data of others, music rights.
5. `ig_publish` → ALWAYS waits for human approval. Never publish without it.

## Caption template
```
<hook — one line>
<2–3 short lines of value>
<CTA: save / share / comment keyword>
.
#tag1 #tag2 ... (5–10, niche > generic)
```
