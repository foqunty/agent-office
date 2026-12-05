"""Gmail agent's own tools. Shared mail tools (mail_list, mail_read, mail_draft, mail_send) live in office/tools/gmail.py."""
import re

from office.tools import S, tool

VIP = re.compile(r"(hoca|mentor|selin|murat|nexa|prof|teacher|manager)", re.I)
DEADLINE = re.compile(r"(bugün|yarın|pazartesi|salı|çarşamba|perşembe|cuma|cumartesi|pazar|\d{1,2}[:.]\d{2}|deadline|teslim|son gün)", re.I)
PROMO = re.compile(r"(indirim|kampanya|unsubscribe|abonelik|newsletter|%\d+)", re.I)
AUTO = re.compile(r"(no-?reply|mailer-daemon|notifications?@)", re.I)


@tool("mail_priority_score", "Deterministic 0-10 priority score for one email (rules from the mail-uslubu skill).",
      {"sender": S("From header"), "subject": S("subject"), "body": S("body text")}, ["sender", "subject"])
def mail_priority_score(ctx, sender: str, subject: str, body: str = ""):
    text = f"{subject} {body}"
    score, why = 0, []
    for cond, pts, label in [(VIP.search(sender + " " + text), 4, "known contact / mentor"),
                             (DEADLINE.search(text), 3, "date or deadline"),
                             ("?" in body, 2, "direct question"), (subject.lower().startswith("re:"), 1, "reply thread"),
                             (PROMO.search(text), -3, "promo"), (AUTO.search(sender), -5, "automated")]:
        if cond:
            score += pts
            why.append(f"{pts:+d} {label}")
    score = max(0, min(10, score))
    level = "urgent" if score >= 7 else ("needs reply" if score >= 4 else "FYI")
    return {"score": score, "level": level, "why": why}
