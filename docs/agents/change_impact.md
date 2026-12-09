# Change Impact Analyst (`change_impact`)

**Department:** Operations · **Reports to:** general_manager

## What it does
When a fact changes (a delivery time, a price, a date, an install command), finds every file that still says the old value and drafts the fix.

## Model
- Primary: `groq/openai/gpt-oss-120b` — Free model; the scan itself is plain Python, the model only explains the hits and drafts new lines.
- Fallback: `ollama/${OLLAMA_MODEL}` → then the office free chain: `groq/openai/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `impact_scan`
- `write_report`
- `ask_colleague`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: none · MCP servers: none (built-in tools)

## Proactive behaviour
- 0 9 * * 1: Compare this week's changed facts in data/workspace/changes.md with the docs and list outdated lines.

## Example tasks
| Input | Output |
|---|---|
| Delivery time went from 3 days to 5 days. What must we update? | impact_scan("3 days", "5 days") + list of files and lines with proposed text |
| The install command is now make up instead of make start | Lines in docs that still say make start |
| The lab moved from Thursday to Friday, which notes mention Thursday? | Matching notes with the line to change |

## Known issues
- Finds the exact old text and simple variants (case, digits with or without space); it does not catch paraphrases.
