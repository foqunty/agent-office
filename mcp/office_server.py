"""The office's own MCP server (stdio). Exposes sekretere_gorev_ver, onay_bekleyenler, butce_durumu, son_raporlar.

Run:  .venv/bin/python mcp/office_server.py     (same as: python -m office mcp)
Claude Code:  claude mcp add agent-office -- "$(pwd)/.venv/bin/python" "$(pwd)/mcp/office_server.py"
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from office.mcp_server import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
