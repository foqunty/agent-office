"""The office's own MCP server (stdio). Exposes ask_secretary, pending_approvals, office_budget, recent_reports.

Run:  .venv/bin/python mcp/office_server.py     (same as: python -m office mcp)
Claude Code:  claude mcp add agent-office -- "$(pwd)/.venv/bin/python" "$(pwd)/mcp/office_server.py"
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from office.mcp_server import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
