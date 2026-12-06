"""Accounting: spend, tokens and remaining budget, computed from the trace table (numbers come from code)."""
from __future__ import annotations

import time

from . import S, tool


def budget_snapshot(memory, cfg) -> dict:
    t = time.localtime()
    month_start = time.mktime((t.tm_year, t.tm_mon, 1, 0, 0, 0, 0, 0, -1))
    day_start = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, 0, 0, -1))
    month = memory.spend_since(month_start)
    today = memory.spend_since(day_start)
    budget = cfg.monthly_budget_usd
    spent = float(month["cost"])
    return {
        "monthly_budget_usd": budget, "spent_this_month_usd": round(spent, 6),
        "remaining_usd": round(max(budget - spent, 0), 6), "used_ratio": round(spent / budget, 4) if budget else 0,
        "tokens_this_month": {"in": month["tokens_in"], "out": month["tokens_out"]}, "llm_calls_this_month": month["calls"],
        "spent_today_usd": round(float(today["cost"]), 6), "tokens_today": today["tokens_in"] + today["tokens_out"],
        "mode": "FREE MODELS ONLY (budget reached)" if spent >= budget else "normal",
        "note": "Calls through subscriptions (Claude CLI, Codex, Antigravity), free tiers and local Ollama cost $0; "
                "their tokens are still counted. Only paid API keys add to spend.",
    }


@tool("budget_status", "Monthly budget, spend, remaining money and tokens (exact numbers from the ledger).")
def budget_status(ctx):
    return budget_snapshot(ctx.memory, ctx.cfg)


@tool("spend_breakdown", "Spend and tokens grouped by agent or by model.",
      {"by": S("'agent' or 'model'"), "days": S("look back N days", "integer")})
def spend_breakdown(ctx, by: str = "agent", days: int = 30):
    by = by if by in {"agent", "model"} else "agent"
    return ctx.memory.spend_by(by, time.time() - days * 86400) or "no spend yet"
