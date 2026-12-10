# General Manager (`general_manager`)

**Department:** Management · **Reports to:** user

## What it does
Gets a status report every 3 hours from all departments: what's done, what's blocked, spend, next priorities.

## Model
- Primary: `claude_cli/claude-opus-5-5` — Claude Opus 5.5: best judgement for reading every department's report and choosing priorities. Runs on the Claude subscription (CLI), so the 3-hourly report costs $0; API Opus is the fallback.
- Fallback: `claude_cli/sonnet`, `codex/default` → then the office free chain: `groq/openai/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `read_reports`
- `office_status`
- `budget_status`
- `spend_breakdown`
- `write_report`
- `list_reminders`
- `ask_colleague`
- `department_summary`
- `office_brief`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: `haftalik-rapor` · MCP servers: `memory`, `thinking`

## Proactive behaviour
- 0 */3 * * *: Write the 3-hourly office status report: per department done / in progress / blocked, spend since last report, top 3 priorities, risks. Save it with write_report.
- 0 9 * * 1: Write the weekly 1-page CEO briefing (3 priorities, risks, missed promises). Load the haftalik-rapor skill.

## Example tasks
| Input | Output |
|---|---|
| What is the status? | Status report per department + spend + 3 priorities |
| (cron every 3 hours) | Saves 'Status report 15:00' with write_report |
| What did we miss this week? | List of open reminders and failed tasks |

## Known issues
- Only knows what is in the trace/reports; work done outside the office is invisible.
