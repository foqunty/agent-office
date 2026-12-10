"""The office as an MCP server (stdio, JSON-RPC 2.0). Zero dependencies.

Tools carry MCP tool annotations (readOnlyHint / destructiveHint / openWorldHint) so clients can tell
safe reads from actions. Irreversible work inside the office still waits for human approval.

Claude Desktop / Claude Code config:
  {"mcpServers": {"agent-office": {"command": "<repo>/.venv/bin/python", "args": ["-m", "office", "mcp"]}}}
"""
from __future__ import annotations

import json
import sys

PROTOCOL = "2025-06-18"

TOOLS = [
    {"name": "ask_secretary", "title": "Give the secretary a task", "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": True},
     "description": "Give a task to the office secretary in one sentence. "
     "The secretary routes it to the right agents and returns the merged answer.",
     "inputSchema": {"type": "object", "properties": {"task": {"type": "string", "description": "the task"}},
                     "required": ["task"]}},
    {"name": "pending_approvals", "title": "Pending approvals", "annotations": {"readOnlyHint": True, "openWorldHint": False},
     "description": "List actions waiting for human approval.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "office_budget", "title": "Budget status", "annotations": {"readOnlyHint": True, "openWorldHint": False},
     "description": "Office budget, spend and tokens.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "recent_reports", "title": "Latest reports", "annotations": {"readOnlyHint": True, "openWorldHint": False},
     "description": "Latest reports written by agents (e.g. general manager status).",
     "inputSchema": {"type": "object", "properties": {"limit": {"type": "integer"}}}},
]
TOOLS.append({**TOOLS[0], "name": "sekretere_gorev_ver", "title": "Give the secretary a task (the name the course brief uses)"})


def _call(office, name: str, args: dict) -> str:
    if name in ("ask_secretary", "sekretere_gorev_ver"):
        ans = office.ask(args["task"], source="mcp")
        return f"[{ans.status}] task #{ans.task_id} · agents: {', '.join(ans.agents) or '-'}\n\n{ans.text}"
    if name == "pending_approvals":
        rows = office.memory.approvals("pending")
        return "\n".join(f"#{a['id']} {a['agent']} → {a['tool']} {a['args']}" for a in rows) or "none"
    if name == "office_budget":
        from .tools.ledger import budget_snapshot
        return json.dumps(budget_snapshot(office.memory, office.cfg), ensure_ascii=False, indent=1)
    if name == "recent_reports":
        rows = office.memory.reports(int(args.get("limit") or 5))
        return "\n\n".join(f"## {r['agent']} · {r['title']}\n{r['body']}" for r in rows) or "no reports"
    raise KeyError(name)


def handle(office, msg: dict) -> dict | None:
    mid, method = msg.get("id"), msg.get("method")
    if mid is None:  # notification
        return None
    try:
        if method == "initialize":
            result = {"protocolVersion": msg.get("params", {}).get("protocolVersion", PROTOCOL),
                      "capabilities": {"tools": {}}, "serverInfo": {"name": "agent-office", "version": "0.1.0"}}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            p = msg.get("params", {})
            text = _call(office, p["name"], p.get("arguments") or {})
            result = {"content": [{"type": "text", "text": text}], "isError": False}
        elif method == "ping":
            result = {}
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method {method}"}}
        return {"jsonrpc": "2.0", "id": mid, "result": result}
    except Exception as exc:  # noqa: BLE001
        return {"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": f"error: {exc}"}],
                                                       "isError": True}}


def main() -> int:
    from .core import Office
    office = Office()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle(office, msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0
