# Backend Developer (`backend`)

**Department:** Software · **Reports to:** tech_lead

## What it does
Builds APIs, databases and scripts in sandbox projects via the Codex CLI.

## Model
- Primary: `claude_cli/claude-opus-5-5` — Claude Opus 5.5 via Claude Code CLI edits files directly in the sandbox; Codex and NVIDIA Nemotron are fallbacks.
- Fallback: `codex/default`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b` → then the office free chain: `groq/openai/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `write_code`
- `fs_list`
- `fs_read`
- `fs_write`
- `repo_scan`
- `ask_colleague`
- `run_tests`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: `superpowers:systematic-debugging`, `agent-skills:code-review-and-quality` · MCP servers: `filesystem`

## Proactive behaviour
- 0 11 * * 1: Weekly backend health check of data/workspace projects with repo_scan: leaked keys, missing tests, missing .env.example. Report.

## Example tasks
| Input | Output |
|---|---|
| Write a REST API for tasks | write_code → app.py + test |
| Suggest a SQLite schema | Tables + migration |
| (Monday cron) | Report of missing security checks and tests |

## Known issues
- Sandbox only; never touches the user's real projects unless they are copied into data/workspace.
