# General Manager (`general_manager`)

**Department:** Management · **Reports to:** user

## What it does
Gets a status report every 3 hours from all departments: what's done, what's blocked, spend, next priorities.

## Model
- Primary: `claude_cli/claude-opus-5-5` — Claude Opus 5.5: best judgement for reading every department's report and choosing priorities. Runs on the Claude subscription (CLI), so the 3-hourly report costs $0; API Opus is the fallback.
- Fallback: `anthropic/claude-opus-5-5`, `anthropic/claude-sonnet-5-5` → then the office free chain: `groq/openai/gpt-oss-120b`, `cerebras/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `zai/glm-4.5-flash`, `sambanova/Meta-Llama-3.3-70B-Instruct`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `read_reports`
- `office_status`
- `budget_status`
- `spend_breakdown`
- `write_report`
- `list_reminders`
- `ask_colleague`
- `department_summary`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: `haftalik-rapor` · MCP servers: `memory`, `thinking`

## Proactive behaviour
- 0 */3 * * *: Write the 3-hourly office status report: per department done / in progress / blocked, spend since last report, top 3 priorities, risks. Save it with write_report.
- 0 9 * * 1: Write the weekly 1-page CEO briefing (3 priorities, risks, missed promises). Load the haftalik-rapor skill.

## Example tasks
| Input | Output |
|---|---|
| Durum nedir? | Departman bazlı durum raporu + harcama + 3 öncelik |
| (cron 3 saatte bir) | write_report ile 'Durum raporu 15:00' kaydı |
| Bu hafta neler kaçtı? | Açık hatırlatmalar ve başarısız görevler listesi |

## Known issues
- Only knows what is in the trace/reports; work done outside the office is invisible.
