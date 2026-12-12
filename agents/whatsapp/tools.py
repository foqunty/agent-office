"""WhatsApp: read exported chats (official "Export chat" .txt files) + send through the WhatsApp Business Cloud API.

Reading personal WhatsApp live needs unofficial clients that break WhatsApp's terms (account bans), so the
office reads chats you export yourself into data/whatsapp/ (or the synthetic demo chats). Sending uses the
official Cloud API (WHATSAPP_TOKEN + WHATSAPP_PHONE_ID) and always waits for human approval.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from pathlib import Path

from office.config import OUT_DIR, ROOT
from office.tools import S, tool

USER_DIR = ROOT / "data" / "whatsapp"
DEMO_DIR = ROOT / "data" / "demo" / "whatsapp"
OUT = OUT_DIR / "whatsapp"  # demo runs (OFFICE_OUT) keep their drafts apart from real ones

# "[05.12.2026 14:03:11] Emma: mesaj"  or  "05.12.2026 14:03 - Emma: mesaj"  (iOS / Android exports)
LINE = re.compile(r"^\[?(\d{1,2}[./]\d{1,2}[./]\d{2,4})[, ]+(\d{1,2}:\d{2})(?::\d{2})?\]?\s*(?:-\s*)?([^:]{1,40}):\s(.*)$")


def _chat_files() -> list[Path]:
    if os.environ.get("OFFICE_DEMO") != "1" and USER_DIR.exists() and any(USER_DIR.glob("*.txt")):
        return sorted(USER_DIR.glob("*.txt"))
    if os.environ.get("OFFICE_DEMO") == "1" or any(os.environ.get(k) == "1" for k in ("OFFICE_DEMO", "OFFICE_MOCK", "OFFICE_PUBLIC_DEMO")):
        return sorted(DEMO_DIR.glob("*.txt"))
    raise RuntimeError("no WhatsApp chats: export a chat (WhatsApp > Export chat, without media) into data/whatsapp/*.txt")


def parse_chat(path: Path) -> list[dict]:
    msgs: list[dict] = []
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        raw = raw.replace("‎", "").strip()
        m = LINE.match(raw)
        if m:
            msgs.append({"date": m.group(1), "time": m.group(2), "from": m.group(3).strip(), "text": m.group(4)})
        elif msgs and raw:  # continuation of a multi-line message
            msgs[-1]["text"] += "\n" + raw
    return msgs


@tool("wa_list_chats", "List WhatsApp chats (exported) with message count and last message time.", untrusted=True)
def wa_list_chats(ctx):
    out = []
    for f in _chat_files():
        msgs = parse_chat(f)
        last = msgs[-1] if msgs else {}
        out.append({"chat": f.stem, "messages": len(msgs), "last": f"{last.get('date', '')} {last.get('time', '')}",
                    "last_from": last.get("from", ""), "source": "demo (synthetic)" if f.parent == DEMO_DIR else "export"})
    return out or "no chats. Export a chat from WhatsApp (Chat → More → Export chat, without media) into data/whatsapp/"


@tool("wa_read_chat", "Read the last N messages of a WhatsApp chat.",
      {"chat": S("chat name (file name without .txt)"), "last": S("number of messages", "integer")}, ["chat"],
      untrusted=True)
def wa_read_chat(ctx, chat: str, last: int = 40):
    for f in _chat_files():
        if f.stem.lower() == chat.lower():
            return parse_chat(f)[-int(last):]
    return f"no chat named {chat!r}"


@tool("wa_draft_reply", "Save a WhatsApp reply draft (does NOT send).",
      {"to": S("chat or phone number"), "text": S("message")}, ["to", "text"])
def wa_draft_reply(ctx, to: str, text: str):
    path = OUT / "drafts" / f"{int(time.time() * 1000)}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"to": to, "text": text}, ensure_ascii=False, indent=1), encoding="utf-8")
    return f"draft saved: {os.path.relpath(path, ROOT)}"


@tool("wa_send", "Send a WhatsApp message via the Business Cloud API. IRREVERSIBLE: requires human approval.",
      {"to": S("phone number in international format, e.g. 905xxxxxxxxx"), "text": S("message")}, ["to", "text"],
      irreversible=True)
def wa_send(ctx, to: str, text: str):
    token, phone_id = os.environ.get("WHATSAPP_TOKEN"), os.environ.get("WHATSAPP_PHONE_ID")
    if token and phone_id and os.environ.get("OFFICE_DEMO") != "1":
        body = {"messaging_product": "whatsapp", "to": re.sub(r"\D", "", to), "type": "text", "text": {"body": text}}
        req = urllib.request.Request(f"https://graph.facebook.com/v21.0/{phone_id}/messages",
                                     data=json.dumps(body).encode(),
                                     headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        resp = json.loads(urllib.request.urlopen(req, timeout=30).read())
        return f"sent, id {resp.get('messages', [{}])[0].get('id')}"
    if os.environ.get("OFFICE_DEMO") != "1" and not getattr(getattr(ctx, "router", None), "mock", False):
        return "error: not sent. WHATSAPP_TOKEN and WHATSAPP_PHONE_ID are missing in .env"  # never a silent local copy
    path = OUT / "sent" / f"{int(time.time() * 1000)}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"to": to, "text": text}, ensure_ascii=False, indent=1), encoding="utf-8")
    return f"(demo mode) written to {os.path.relpath(path, ROOT)}"
