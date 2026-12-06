# Marketing Manager (`marketing_manager`)

**Department:** Marketing · **Reports to:** general_manager

## What it does
Owns the Instagram strategy: weekly content plan, coordinates trend watcher, and content creator.

## Model
- Primary: `cohere/command-a-03-2025` — Cohere Command A: strong business/strategy writing from a different model family (diversity), free trial key. Mistral Large is the fallback once a Mistral plan is active.
- Fallback: `mistral/mistral-large-latest`, `openrouter/openrouter/free` → then the office free chain: `groq/openai/gpt-oss-120b`, `cerebras/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `zai/glm-4.5-flash`, `sambanova/Meta-Llama-3.3-70B-Instruct`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `read_reports`
- `ig_list_drafts`
- `trends_fetch`
- `write_report`
- `cal_events`
- `ask_colleague`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: none · MCP servers: `memory`

## Proactive behaviour
- 0 10 * * 1: Weekly content plan: 3 posts with goal, format, hook, best day/time, based on the latest trend report. Save with write_report.

## Example tasks
| Input | Output |
|---|---|
| Bu haftanın içerik planı | 3 post planı |
| Portföy projemi tanıtalım | Kampanya akışı |
| (Pazartesi cron) | Haftalık plan raporu |

## Known issues
- No real Instagram analytics or publishing yet (no Instagram API connection).
