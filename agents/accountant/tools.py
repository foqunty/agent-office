"""Accountant's own tools: month-end forecast and per-agent daily budget check (numbers from code)."""
import calendar
import time

from office.tools import S, tool


@tool("cost_forecast", "Project this month's total spend from the spend so far (linear), and say if the budget holds.")
def cost_forecast(ctx):
    from office.tools.ledger import budget_snapshot
    snap = budget_snapshot(ctx.memory, ctx.cfg)
    t = time.localtime()
    days = calendar.monthrange(t.tm_year, t.tm_mon)[1]
    forecast = snap["spent_this_month_usd"] / max(t.tm_mday, 1) * days
    return {"spent_so_far_usd": snap["spent_this_month_usd"], "day": t.tm_mday, "days_in_month": days,
            "forecast_month_end_usd": round(forecast, 4), "budget_usd": snap["monthly_budget_usd"],
            "verdict": "over budget at this pace" if forecast > snap["monthly_budget_usd"] else "within budget"}


@tool("agent_budget_check", "Each agent's spend today vs its budget_usd_per_day from agent.yaml.")
def agent_budget_check(ctx):
    t = time.localtime()
    day_start = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, 0, 0, -1))
    spent = {r["agent"]: r["cost"] or 0 for r in ctx.memory.spend_by("agent", day_start)}
    return [{"agent": a.name, "today_usd": round(spent.get(a.name, 0), 6), "daily_budget_usd": a.budget_usd_per_day,
             "over": spent.get(a.name, 0) >= a.budget_usd_per_day} for a in ctx.cfg.agents.values()]
