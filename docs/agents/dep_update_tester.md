# Dependency Update Tester (`dep_update_tester`)

**Department:** Software · **Reports to:** tech_lead

## What it does
Tries one dependency update in two throwaway copies of a project, runs the same tests before and after, and reports changed versions and newly broken tests.

## Model
- Primary: `groq/openai/gpt-oss-120b` — Free model; copying, pinning and running tests is plain Python, the model only explains the diff.
- Fallback: `ollama/${OLLAMA_MODEL}` → then the office free chain: `groq/openai/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `dep_compare`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: none · MCP servers: none (built-in tools)

## Proactive behaviour
- 0 10 * * 2: Check whether the pinned updates listed in data/workspace/updates.md break the demo project tests.

## Example tasks
| Input | Output |
|---|---|
| Does textkit 2.0 break data/demo/depproject? | dep_compare("depproject", "textkit", "2.0") after approval -> before/after test table, newly failing tests |
| Try requests 2.32 on our sandbox project | dep_compare with live=true only when the user asks to download; otherwise offline wheels only |
| Which tests broke after the update? | The list of tests that passed before and fail after, with the first error line |

## Known issues
- Offline mode needs the versions under the project's vendor/ folder; downloading is a separate run the user starts.
- Compares one package at a time.
