# Secretary (`secretary`)

**Department:** Front desk · **Reports to:** user

## What it does
Single entry point. Splits the user's sentence into sub-tasks, routes them to the right agents (sequential or parallel), merges results, asks when information is missing.

## Model
- Primary: `codex/default` — GPT-5.5 (best OpenAI model) on the Codex subscription plans and routes at $0. Kept off Claude so no company exceeds 40% of the agents (Claude already runs 6 of 14).
- Fallback: `claude_cli/sonnet`, `groq/openai/gpt-oss-120b` → then the office free chain: `groq/openai/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `office_status`
- `list_reminders`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: none · MCP servers: none (built-in tools)

## Proactive behaviour
- none (works on request)

## Example tasks
| Input | Output |
|---|---|
| Before Thursday's meeting, summarize Emma's last 3 mails and tell the team if the meeting moves | gmail → time_manager (parallel), results merged; the mail draft to the team waits for approval |
| Postpone that meeting | Asks back: which meeting? |
| Delete all mails | Refuses / asks for approval step by step |

## Known issues
- Very long multi-part sentences can be split into too many steps (cost).
- Keyword fallback router is less precise than the model planner.
