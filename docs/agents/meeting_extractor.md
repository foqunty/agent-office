# Meeting Action Extractor (`meeting_extractor`)

**Department:** Management · **Reports to:** general_manager

## What it does
Turns meeting notes into decisions and action items, each with its source sentence, owner and due date, marks what is missing, and writes review-ready task drafts and a Markdown report; creates nothing outside without your approval.

## Model
- Primary: `groq/openai/gpt-oss-120b` — Free model; the extraction rules are plain Python, the model can reword titles.
- Fallback: `ollama/${OLLAMA_MODEL}` → then the office free chain: `groq/openai/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `meeting_extract`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: none · MCP servers: none (built-in tools)

## Proactive behaviour
- 0 17 * * 1-5: Extract decisions and actions from today's notes in data/workspace/meetings.

## Example tasks
| Input | Output |
|---|---|
| Extract actions from data/demo/meetings/weekly-sync.md | meeting_extract -> decisions, actions with owner and due, missing fields, report path |
| Who owns the pricing page change? | The action line with its source sentence and owner |
| Put these into the calendar | Says that calendar entries need the Time Manager and your approval; only drafts are made here |

## Known issues
- Finds owners written as @name, 'Name:' or 'Name will'; an owner only implied by context is marked missing.
