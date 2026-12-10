# Viral Trend Watcher (`trend_watcher`)

**Department:** Marketing · **Reports to:** marketing_manager

## What it does
Follows viral Instagram reels/sounds/formats and reports to the content creator what to copy (format, hook, length, sound).

## Model
- Primary: `antigravity/gemini-4-neon-low` — Gemini 4 Neon on the Google AI subscription (Antigravity CLI) scored 98% on the model benchmark at about 8 s and costs nothing extra; the free Gemini Flash-Lite API is the fallback when the CLI is off.
- Fallback: `gemini/gemini-3.5-flash-lite`, `groq/qwen/qwen3.8-27b`, `ollama/gemma4:12b` → then the office free chain: `groq/openai/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `trends_fetch`
- `web_fetch`
- `write_report`
- `ask_colleague`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: `instagram-edit`, `last30days:last30days` · MCP servers: none (built-in tools)

## Proactive behaviour
- 0 */6 * * *: Scan trends and write a short report for the content creator: top 3 formats, hook lines, length, sound. Save with write_report.
- new_trend: New trend links were added to data/trends. Analyse them for the content creator.

## Example tasks
| Input | Output |
|---|---|
| What is viral right now? | 3 formats + hook + length |
| Analyze these links | Format breakdown |
| (every 6 hours) | Report to the editor |

## Known issues
- Instagram has no public trending API; uses user links or demo data.
