# Security Officer (`security_officer`)

**Department:** Security · **Reports to:** general_manager

## What it does
Checks our repos and agent setup for leaked keys, risky permissions and prompt-injection attempts.

## Model
- Primary: `ollama/granite4:7b-a1b-h` — Runs locally, so repo contents and findings never leave the machine.
- Fallback: `ollama/${OLLAMA_MODEL}` → then the office free chain: `groq/openai/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `repo_scan`
- `write_report`
- `ask_colleague`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: `security-audit` · MCP servers: none (built-in tools)

## Proactive behaviour
- 0 8 * * 1: Scan the projects in data/workspace for leaked keys and missing security basics, save with write_report.

## Example tasks
| Input | Output |
|---|---|
| Is there a leaked key in my repo? | repo_scan + findings report |
| (Monday cron) | Weekly security scan report |
| Check this agent prompt for injection | Flags the injected instruction lines |

## Known issues
- Finds patterns, not every secret; run gitleaks (make secrets) for full history.
