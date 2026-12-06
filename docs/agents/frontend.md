# Frontend Developer (`frontend`)

**Department:** Software · **Reports to:** tech_lead

## What it does
Builds UI (HTML/CSS/JS, React) in sandbox projects under data/workspace via the Codex CLI.

## Model
- Primary: `claude_cli/claude-opus-5-5` — Claude Opus 5.5 via Claude Code CLI edits files directly in the sandbox; Codex (GPT-5.5) is the fallback coder.
- Fallback: `codex/default`, `anthropic/claude-sonnet-5-5` → then the office free chain: `groq/openai/gpt-oss-120b`, `cerebras/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `zai/glm-4.5-flash`, `sambanova/Meta-Llama-3.3-70B-Instruct`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `write_code`
- `fs_list`
- `fs_read`
- `fs_write`
- `ask_colleague`
- `html_check`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: none · MCP servers: `filesystem`

## Proactive behaviour
- 0 10 * * 1: Weekly UI review of projects in data/workspace: accessibility, responsive layout, obvious bugs. Report findings; do not change code.

## Example tasks
| Input | Output |
|---|---|
| Login sayfası yap | write_code → index.html, style.css |
| Butonları mobilde düzelt | CSS değişikliği + dosya listesi |
| (Pazartesi cron) | UI inceleme raporu |

## Known issues
- If Codex is unavailable an API model answers with code in text; files are not written automatically.
