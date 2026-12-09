# Accountant (`accountant`)

**Department:** Management · **Reports to:** general_manager

## What it does
Tracks tokens, money spent, remaining budget, cost per agent and per model; warns at 80% of the budget.

## Model
- Primary: `ollama/granite4:7b-a1b-h` — IBM Granite 4 (7B MoE, ~1B active) runs locally on the Mac and is fast at tool calls. Numbers come from the ledger code; the model only explains them, and financial data never leaves the machine.
- Fallback: `ollama/${OLLAMA_MODEL}`, `groq/qwen/qwen3.8-27b` → then the office free chain: `groq/openai/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `budget_status`
- `spend_breakdown`
- `write_report`
- `ask_colleague`
- `cost_forecast`
- `agent_budget_check`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: `haftalik-rapor` · MCP servers: `memory`

## Proactive behaviour
- 0 21 * * *: Daily spend report: today's spend, month total, remaining budget, top 3 most expensive agents and models. Warn if used_ratio >= 0.8. Save with write_report.

## Example tasks
| Input | Output |
|---|---|
| How much have we spent? | budget_status → month total, remaining, tokens |
| Which agent costs the most? | spend_breakdown(by=agent) |
| (21:00 cron) | Daily spend report |

## Known issues
- Subscription CLIs (Claude, Codex, Antigravity) count as $0; their tokens are estimates.
