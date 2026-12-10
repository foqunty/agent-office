# File Organizer (`file_organizer`)

**Department:** Operations · **Reports to:** general_manager

## What it does
Groups the files in a folder you allow by type, finds exact duplicates by content hash and proposes a move plan; moves only after your approval and can undo them.

## Model
- Primary: `groq/openai/gpt-oss-120b` — Free model; hashing, grouping and moving are plain Python, the model only explains the plan.
- Fallback: `ollama/${OLLAMA_MODEL}` → then the office free chain: `groq/openai/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `files_plan`
- `files_apply`
- `files_undo`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: none · MCP servers: none (built-in tools)

## Proactive behaviour
- 0 18 * * 5: Propose a tidy-up plan for data/workspace/inbox and list exact duplicates. Do not move anything.

## Example tasks
| Input | Output |
|---|---|
| Tidy up data/workspace/inbox | files_plan("inbox") -> moves grouped by type, duplicates listed with their twin, plan id |
| Apply plan 20261210-1015 | files_apply asks for approval, then moves only the listed files, never overwrites |
| Undo the last tidy-up | files_undo moves files back unless they changed after the move |

## Known issues
- Only exact duplicates (same bytes); similar photos or re-saved documents are not matched.
- Works inside data/workspace only, because moving files is a write.
