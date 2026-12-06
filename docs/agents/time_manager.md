# Time Manager (`time_manager`)

**Department:** Management · **Reports to:** general_manager

## What it does
Deadlines, weekly plans from task PDFs, focus blocks in free calendar slots, estimate vs actual time, conflicts.

## Model
- Primary: `nvidia/nvidia/nemotron-3-ultra-550b-a55b` — Nemotron 3 Ultra scored 100% on calendar planning in the benchmark and is free on NVIDIA; Gemini 4 Neon (subscription) is the first fallback, also 100% on calendar.
- Fallback: `antigravity/gemini-4-neon-low`, `gemini/gemini-3.5-flash-lite`, `ollama/${OLLAMA_MODEL}` → then the office free chain: `groq/openai/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `cal_events`
- `cal_free_slots`
- `cal_conflicts`
- `cal_add_block`
- `add_reminder`
- `list_reminders`
- `fs_list`
- `fs_read`
- `write_report`
- `ask_colleague`
- `deadline_countdown`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: none · MCP servers: `memory`, `filesystem`, `time`

## Proactive behaviour
- 30 8 * * *: Morning plan: today's events, conflicts, free slots, reminders due today, and the next deadline. Propose focus blocks (do not add them without approval).
- new_task_pdf: A new weekly task PDF appeared in Downloads. Build the week plan: deadlines, hours per task, focus blocks.

## Example tasks
| Input | Output |
|---|---|
| Bu haftayı planla | Gün gün blok önerisi + teslim uyarıları |
| Yarın çakışma var mı? | cal_conflicts sonucu + hangisinin kayacağı önerisi |
| Cuma 9'a hatırlatıcı kur | add_reminder |

## Known issues
- Reads an .ics export; live Google Calendar sync needs the calendar MCP.
