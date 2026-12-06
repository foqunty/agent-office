# Security policy

## Reporting a problem
Please do not open a public issue for a security problem. Use GitHub's private
[security advisory form](https://github.com/foqunty/agents-workflow/security/advisories/new) instead.
You can expect a first answer within 3 days.

## What the office promises
- Irreversible tools (mail and WhatsApp send, calendar add, running tests, MCP write/delete) never run without a
  human approval.
- Outside content (mail, chats, web pages, MCP results, stored memory) is wrapped as `<untrusted>` data, scanned for
  injection patterns, and marks the task as tainted: memory writes after that need approval too.
- Private agents (Gmail, WhatsApp) never fall back to a free or third-party model, and once private context reaches
  another agent, that agent may only use local models or the user's own subscriptions (Claude, Codex).
- The panel listens on 127.0.0.1 only and rejects cross-origin requests.
- `.env` is gitignored; gitleaks scans the full history on every push.

## In scope
Prompt injection that leads to an action without approval, data leaving a private agent, sandbox escapes from
`data/workspace` / `data/out`, secrets reaching git or logs.
