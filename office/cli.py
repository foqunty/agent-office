"""Command line: `office "task"`, `office serve`, `office approvals`, `office approve 3`, `office models` ..."""
from __future__ import annotations

import argparse
import json
import os
import sys

COMMANDS = {"serve", "approvals", "approve", "reject", "models", "agents", "budget", "tick", "trace",
            "reports", "mcp", "mcp-status", "cards", "run", "doctor"}


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] not in COMMANDS and not argv[0].startswith("-"):
        argv = ["ask", " ".join(argv)]
    p = argparse.ArgumentParser(prog="office", description="Agent Office — one secretary, 14 specialists.")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("ask").add_argument("text")
    s = sub.add_parser("serve", help="panel + scheduler on http://localhost:8765")
    s.add_argument("--port", type=int, default=int(os.environ.get("PORT") or 8765))  # Render sets PORT
    s.add_argument("--no-scheduler", action="store_true")
    sub.add_parser("approvals")
    sub.add_parser("approve").add_argument("id", type=int)
    sub.add_parser("reject").add_argument("id", type=int)
    sub.add_parser("models", help="which model each agent will actually use right now")
    sub.add_parser("doctor", help="check Python, port, CLIs, Ollama and keys, and say how to fix what is missing")
    sub.add_parser("agents")
    sub.add_parser("budget")
    sub.add_parser("tick", help="run due proactive triggers once")
    sub.add_parser("trace").add_argument("task_id", type=int)
    sub.add_parser("reports")
    sub.add_parser("mcp", help="run the office as an MCP server (stdio)")
    sub.add_parser("mcp-status", help="connect to every configured MCP server and list its tools")
    sub.add_parser("cards", help="generate docs/agents/*.md from agent.yaml")
    r = sub.add_parser("run", help="run one agent directly")
    r.add_argument("agent")
    r.add_argument("text")
    args = p.parse_args(argv)
    if not args.cmd:
        p.print_help()
        return 0

    if args.cmd == "mcp":
        from .mcp_server import main as mcp_main
        return mcp_main()
    if args.cmd == "cards":
        from .cards import write_cards
        print("\n".join(write_cards()))
        return 0

    from .core import Office
    office = Office()

    if args.cmd == "ask":
        ans = office.ask(args.text)
        print(f"\n[{ans.status}] task #{ans.task_id} · agents: {', '.join(ans.agents) or '-'} · plan: {ans.plan.source}\n")
        print(ans.text)
    elif args.cmd == "run":
        print(office.run_agent(args.agent, args.text, source="cli"))
    elif args.cmd == "serve":
        from .panel import serve
        serve(office, port=args.port, scheduler=not args.no_scheduler)
    elif args.cmd == "approvals":
        rows = office.memory.approvals("pending")
        if not rows:
            print("no pending approvals")
        for a in rows:
            print(f"#{a['id']} {a['agent']} → {a['tool']} {a['args']}")
    elif args.cmd == "approve":
        print(office.approve(args.id))
    elif args.cmd == "reject":
        print(office.reject(args.id))
    elif args.cmd == "doctor":
        from .doctor import run as doctor
        return doctor(office)
    elif args.cmd == "models":
        for row in office.model_status():
            mark = "[ok]" if row["active"] == row["primary"] else ("[fallback]" if row["active"] else "[none]")
            print(f"{mark:<10} {row['agent']:<18} primary={row['primary']:<34} active={row['active']}")
    elif args.cmd == "agents":
        for a in office.cfg.agents.values():
            print(f"{'●' if a.enabled else '○'} {a.name:<18} {a.department:<14} {a.model}")
    elif args.cmd == "budget":
        from .tools.ledger import budget_snapshot
        print(json.dumps(budget_snapshot(office.memory, office.cfg), indent=1, ensure_ascii=False))
    elif args.cmd == "tick":
        from .scheduler import tick
        print("\n".join(tick(office)) or "nothing due")
    elif args.cmd == "trace":
        for s in office.memory.steps(args.task_id):
            print(f"{s['agent']:<16} {s['kind']:<9} {s['model'] or '':<32} ${s['cost']:.5f} {s['detail'][:140]}")
    elif args.cmd == "mcp-status":
        for s in office.mcp.servers:
            office.mcp.tool_names(s)
        users = {}
        for a in office.cfg.agents.values():
            for m in a.mcp:
                users.setdefault(m, []).append(a.name)
        for row in office.mcp.status():
            mark = "[ok]" if row["connected"] else "[off]"
            print(f"{mark:<5} {row['server']:<11} {len(row['tools']):>2} tools · used by: {', '.join(users.get(row['server'], [])) or '-'}"
                  + ("" if row["connected"] else f" · {row['why']}"))
        office.mcp.close()
    elif args.cmd == "reports":
        for r in office.memory.reports(10):
            print(f"--- #{r['id']} {r['agent']} · {r['title']}\n{r['body'][:800]}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
