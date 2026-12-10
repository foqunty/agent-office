# Marketing Manager (`marketing_manager`)

**Department:** Marketing · **Reports to:** general_manager

## What it does
Owns the Instagram strategy: weekly content plan, coordinates trend watcher, and content creator.

## Model
- Primary: `cohere/command-a-03-2025` — Cohere Command A: strong business/strategy writing from a different model family (diversity), free trial key. Gemini 4 Neon on the subscription and OpenRouter free are the fallbacks.
- Fallback: `antigravity/gemini-4-neon-low`, `openrouter/openrouter/free` → then the office free chain: `groq/openai/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `read_reports`
- `ig_list_drafts`
- `trends_fetch`
- `write_report`
- `cal_events`
- `ask_colleague`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: `marketing-skills:copywriting`, `marketing-skills:social`, `humanizer:humanizer` · MCP servers: `memory`

## Proactive behaviour
- 0 10 * * 1: Weekly content plan: 3 posts with goal, format, hook, best day/time, based on the latest trend report. Save with write_report.

## Example tasks
| Input | Output |
|---|---|
| This week's content plan | Plan for 3 posts |
| Let's promote my portfolio project | Campaign flow |
| (Monday cron) | Weekly plan report |

## Known issues
- No real Instagram analytics or publishing yet (no Instagram API connection).
