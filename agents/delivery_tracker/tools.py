"""Delivery Tracker: record delivery results as their own steps; read the state per task."""
import json

from office.delivery import state
from office.tools import S, tool

STATUSES = ("delivered", "failed", "unknown")


@tool("delivery_record", "Record the result of delivering an output (does not send anything).",
      {"task_id": S("task id", "integer"), "channel": S("e.g. email, slack, file"), "status": S("delivered | failed | unknown"),
       "reason": S("why, in a few words")}, ["task_id", "channel", "status"])
def delivery_record(ctx, task_id: int, channel: str, status: str, reason: str = ""):
    if status not in STATUSES:
        return f"error: status must be one of {', '.join(STATUSES)}"
    ctx.memory.step(int(task_id), ctx.agent, "delivery", json.dumps({"channel": channel[:40], "status": status, "reason": reason[:200]}))
    return state(ctx.memory.steps(int(task_id)))


@tool("delivery_status", "Produced / Delivered / Needs check for recent tasks with outputs, with the reason.",
      {"task_id": S("one task id, 0 for all recent", "integer")}, [])
def delivery_status(ctx, task_id: int = 0):
    ids = [int(task_id)] if task_id else [t["id"] for t in ctx.memory.tasks(50)]
    rows = []
    for i in ids:
        st = state(ctx.memory.steps(i))
        if st:
            rows.append({"task_id": i, **st})
    return {"tasks": rows}
