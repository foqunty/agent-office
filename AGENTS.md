# Notes for coding agents (Claude Code, Codex, Copilot)

- Python 3.11+, stdlib first; only dependency is PyYAML. Run `make test` before you finish; it needs no keys.
- Tests must never read `.env` or real data: they set `OFFICE_NO_DOTENV=1`, `OFFICE_MOCK=1`, `OFFICE_DB=:memory:`.
- Agents live in `agents/<name>/` (`agent.yaml`, `prompt.md`, `tools.py`); shared tools in `office/tools/`.
- Never weaken: approval for `irreversible` tools, `<untrusted>` wrapping, taint/privacy propagation,
  Gmail and WhatsApp staying private (no free chain), MCP allowlists and pinned arguments.
- No emoji anywhere. No real names, emails, phone numbers or keys; demo user is Alfred (`alfred@example.com`).
- After editing an `agent.yaml`, run `make cards` so `docs/agents/` stays in sync.
