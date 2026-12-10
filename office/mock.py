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
    # Agents: if the last message is a tool result, finish; otherwise answer with a readable demo line.
    if user.startswith("[tool result"):
        return say(user, "Araç sonucu işlendi; ayrıntılar görev kaydında.", "Tool result processed; details are in the task trace.")
    task = user.split("\n\n(", 1)[0][:160]
    return say(user, f"Demo çıktısı: “{task}” için ilk inceleme hazır. Canlı modelde ajan bunu gerçek verilerle yapar.",
               f"Demo output: first review of “{task}” is ready. With a live model the agent does it on real data.")
