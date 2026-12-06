# MCP in Agent Office

The office is both an **MCP client** (it uses external MCP servers as tools) and an **MCP server**
(Claude Desktop / Claude Code can hand it tasks).

## 1. MCP servers the office uses (client)

Configured in `office.yaml → mcp_servers`. They start lazily, the first time an agent that uses them runs.
Their tools show up to agents as `mcp_<server>__<tool>` and go through the same permission, approval,
tracing and untrusted-content rules as built-in tools.

| Server | Source | Tools | Used by | Approval needed for |
|---|---|---|---|---|
| `filesystem` | `@modelcontextprotocol/server-filesystem` (sandbox: `data/workspace`, `data/out`) | 16 (read/write/search/list) | tech_lead, frontend, backend, code_comparator, time_manager | write_file, edit_file, move_file, create_directory |
| `memory` | `@modelcontextprotocol/server-memory` (`memory/knowledge-graph.jsonl`) | 9 (entities, relations, observations) | general_manager, accountant, time_manager, marketing_manager, gmail | delete_*; any write after reading outside content |
| `thinking` | `@modelcontextprotocol/server-sequential-thinking` | 1 (step-by-step reasoning) | general_manager, tech_lead, code_comparator | – |
| `time` | `mcp-server-time` (Python, `make mcp-extras`) | 3 (current time, time-zone conversion) | time_manager | – |
| `git` | `mcp-server-git` (Python, `make mcp-extras`), this repo only | 6 read-only (status, log, diffs, show, branch); repo path pinned, option-like arguments refused | tech_lead | – (read-only allowlist) |
| `github` | GitHub remote MCP `https://api.githubcopilot.com/mcp/` (needs `GITHUB_TOKEN`) | 6 read-only (search repos/code, files, commits, issues, PRs) | github_scout, code_comparator, tech_lead | – (read-only allowlist) |

Check them: `make mcp-status` (or `.venv/bin/python -m office mcp-status`).

A server that is missing or broken never stops the office: the agent simply runs without those tools.
Requirements: Node.js (`npx`) for the three official Node servers, `make mcp-extras` for time and git, `GITHUB_TOKEN` for GitHub.

The office's own MCP tools carry MCP tool annotations: the three status tools are `readOnlyHint: true`,
`sekretere_gorev_ver` is not read-only but is not destructive either, because anything irreversible waits for approval.

## 2. The office as an MCP server

Tools exposed: `sekretere_gorev_ver` (give the secretary a task), `onay_bekleyenler` (pending approvals),
`butce_durumu` (budget), `son_raporlar` (latest agent reports).

**Claude Code**
```bash
claude mcp add agent-office -- "$(pwd)/.venv/bin/python" -m office mcp
```

**Claude Desktop** → Settings → Developer → Edit Config (`claude_desktop_config.json`):
```json
{
  "mcpServers": {
    "agent-office": {
      "command": "/ABSOLUTE/PATH/agent-office/.venv/bin/python",
      "args": ["-m", "office", "mcp"],
      "cwd": "/ABSOLUTE/PATH/agent-office"
    }
  }
}
```
Then ask Claude: *"sekretere_gorev_ver: Perşembeki toplantıdan önce Selin'in son 3 mailini özetle"*.
