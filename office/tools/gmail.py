"""Gmail: real IMAP (read-only) + SMTP when GMAIL_IMAP_* is set, otherwise the synthetic demo inbox."""
from __future__ import annotations

import email
import email.policy
import imaplib
import json
import os
import smtplib
import time
import uuid
from email.message import EmailMessage
from pathlib import Path

from ..config import OUT_DIR, ROOT
from . import S, tool

DEMO_INBOX = ROOT / "data" / "demo" / "inbox"
OUT = OUT_DIR


def _real() -> bool:
    if os.environ.get("OFFICE_DEMO") == "1":  # demo / screen recording → synthetic inbox only
        return False
    return bool(os.environ.get("GMAIL_IMAP_USER") and os.environ.get("GMAIL_IMAP_APP_PASSWORD"))


def _parse(raw: bytes, mid: str) -> dict:
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    body = msg.get_body(preferencelist=("plain", "html"))
    text = body.get_content() if body else ""
    return {"id": mid, "from": str(msg["from"]), "to": str(msg["to"]), "subject": str(msg["subject"]),
            "date": str(msg["date"]), "body": text.strip()[:4000]}


def _demo_messages() -> list[dict]:
    return [_parse(p.read_bytes(), p.stem) for p in sorted(DEMO_INBOX.glob("*.eml"))]


def _imap():
    box = imaplib.IMAP4_SSL("imap.gmail.com")
    box.login(os.environ["GMAIL_IMAP_USER"], os.environ["GMAIL_IMAP_APP_PASSWORD"])
    box.select("INBOX", readonly=True)
    return box


def _imap_messages(limit: int, query: str) -> list[dict]:
    """Ids are IMAP UIDs: they stay valid, so mail_read can open any search result, not only recent mail."""
    box = _imap()
    criteria = f'(X-GM-RAW "{query}")' if query else "ALL"
    _, ids = box.uid("search", None, criteria)
    out = []
    for uid in ids[0].split()[-limit:][::-1]:
        _, data = box.uid("fetch", uid, "(BODY.PEEK[])")
        out.append(_parse(data[0][1], uid.decode()))
    box.logout()
    return out


def _imap_read(uid: str) -> dict | None:
    if not uid.isdigit():
        return None
    box = _imap()
    _, data = box.uid("fetch", uid, "(BODY.PEEK[])")
    box.logout()
    return _parse(data[0][1], uid) if data and data[0] else None


@tool("mail_list", "List recent emails (id, from, subject, date, first 200 chars).",
      {"limit": S("max messages", "integer"), "query": S("optional search text")}, untrusted=True)
def mail_list(ctx, limit: int = 20, query: str = ""):
    msgs = _imap_messages(limit, query) if _real() else _demo_messages()
    if query and not _real():
        q = query.lower()
        msgs = [m for m in msgs if q in json.dumps(m, ensure_ascii=False).lower()]
    return [{**{k: m[k] for k in ("id", "from", "subject", "date")}, "preview": m["body"][:200]}
            for m in msgs[:limit]]


@tool("mail_read", "Read one email by id.", {"id": S("message id")}, ["id"], untrusted=True)
def mail_read(ctx, id: str):
    if _real():
        return _imap_read(str(id)) or f"no message {id}"
    for m in _demo_messages():
        if m["id"] == id:
            return m
    return f"no message {id}"


@tool("mail_draft", "Save a reply draft (does NOT send).",
      {"to": S("recipient"), "subject": S("subject"), "body": S("body")}, ["to", "subject", "body"])
def mail_draft(ctx, to: str, subject: str, body: str):
    draft_id = f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:8]}"  # unique: two drafts never share a file
    path = OUT / "drafts" / f"{draft_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        f.write(json.dumps({"id": draft_id, "task_id": ctx.task_id if ctx else None, "to": to, "subject": subject,
                            "body": body}, ensure_ascii=False, indent=1))
    if ctx and ctx.memory:
        ctx.memory.step(ctx.task_id, ctx.agent, "output", json.dumps({"type": "draft", "id": draft_id, "to": to,
                        "subject": subject, "body": body[:1200], "path": os.path.relpath(path, ROOT)}, ensure_ascii=False))
    return f"draft saved: {os.path.relpath(path, ROOT)} (id {draft_id})"


@tool("mail_send", "Send an email. IRREVERSIBLE: requires human approval.",
      {"to": S("recipient"), "subject": S("subject"), "body": S("body")}, ["to", "subject", "body"],
      irreversible=True)
def mail_send(ctx, to: str, subject: str, body: str):
    if _real():
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = os.environ["GMAIL_IMAP_USER"], to, subject
        msg.set_content(body)
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
            s.login(os.environ["GMAIL_IMAP_USER"], os.environ["GMAIL_IMAP_APP_PASSWORD"])
            s.send_message(msg)
        return f"sent to {to}"
    if os.environ.get("OFFICE_DEMO") != "1" and not getattr(getattr(ctx, "router", None), "mock", False):
        return "error: not sent. GMAIL_IMAP_USER and GMAIL_IMAP_APP_PASSWORD are missing in .env"
    path = OUT / "sent" / f"{int(time.time() * 1000)}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"to": to, "subject": subject, "body": body}, ensure_ascii=False, indent=1))
    return f"(demo mode) written to {os.path.relpath(path, ROOT)}"
