"""Deterministic fake model for tests and CI (OFFICE_MOCK=1). No network, no keys."""
from __future__ import annotations

import json


def mock_responder(office, messages: list[dict], json_mode: bool) -> str:
    system = messages[0].get("content", "") if messages else ""
    user = next((m["content"] for m in reversed(messages) if m.get("role") == "user"), "")
    if system.startswith("SECRETARY_PLANNER"):
        plan = office.secretary.keyword_plan(user)
        return json.dumps({"clarify": plan.clarify, "steps": plan.steps}, ensure_ascii=False)
    from .secretary import say
    if system.startswith("SECRETARY_MERGE"):
        return say(user.split("\n\n## ", 1)[0], "Ajanların sonucu:\n", "Agents' results:\n") + user[user.find("## "):]
    # Agents: if the last message is a tool result, finish with it; otherwise answer with a readable demo line.
    if user.startswith("[tool result"):
        return say(user, "Araç sonucu:\n", "Tool result:\n") + user.split("\n", 1)[-1][:1500]
    call = _demo_call(system, user)
    if call:  # the README demo runs real tools on the synthetic calendar and inbox, so the task leaves a file to open
        return "```tool\n" + json.dumps(call, ensure_ascii=False) + "\n```"
    task = user.split("\n\n(", 1)[0][:160]
    return say(user, f"Demo çıktısı: “{task}” için ilk inceleme hazır. Canlı modelde ajan bunu gerçek verilerle yapar.",
               f"Demo output: first review of “{task}” is ready. With a live model the agent does it on real data.")


def _demo_call(system: str, user: str) -> dict | None:
    """The one deterministic tool step per agent for the demo request: the synthetic calendar's week and Emma's inbox."""
    low = user.lower()
    if "# Agent: time_manager" in system and ("conflict" in low or "çakış" in low):
        return {"name": "cal_conflicts", "arguments": {"start": "2026-12-07", "days": 7}}
    if "# Agent: gmail" in system and "emma" in low and ("draft" in low or "taslak" in low):
        return {"name": "mail_draft", "arguments": {"to": "emma.carter@example.com", "subject": "Re: Thursday's meeting",
                "body": "Hi Emma,\n\nThursday 14:00 overlaps with the 14:30 setup test, so I moved the setup test. "
                        "Can we keep 14:00 for the demo meeting?\n\nBest,\nAlfred"}}
    return None
