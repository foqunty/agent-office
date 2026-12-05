"""Deterministic fake model for tests and CI (OFFICE_MOCK=1). No network, no keys."""
from __future__ import annotations

import json


def mock_responder(office, messages: list[dict], json_mode: bool) -> str:
    system = messages[0].get("content", "") if messages else ""
    user = next((m["content"] for m in reversed(messages) if m.get("role") == "user"), "")
    if system.startswith("SECRETARY_PLANNER"):
        plan = office.secretary.keyword_plan(user)
        return json.dumps({"clarify": plan.clarify, "steps": plan.steps}, ensure_ascii=False)
    if system.startswith("SECRETARY_MERGE"):
        return "Birleşik cevap:\n" + user.split("\n\n", 1)[-1]
    # Agents: if the last message is a tool result, finish; otherwise answer directly.
    if user.startswith("[tool result"):
        return "Tamamlandı (mock): araç sonucu işlendi."
    return ""
