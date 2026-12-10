# Progress Auditor (`progress_auditor`)

**Department:** Management · **Reports to:** general_manager

## What it does
Spots repeated errors, hand-offs that go back and forth without a result, and steps stuck on a missing output; explains why in the trace and offers a limited re-plan, a question to you, or a stop.

## Model
- Primary: `groq/openai/gpt-oss-120b` — Free model; the checks are plain Python over the stored steps.
- Fallback: `ollama/${OLLAMA_MODEL}` → then the office free chain: `groq/openai/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `progress_check`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: none · MCP servers: none (built-in tools)

## Proactive behaviour
- */30 9-18 * * 1-5: Check running and partial tasks for loops and steps that make no progress.

## Example tasks
| Input | Output |
|---|---|
| Task 14 has been running for an hour | progress_check(14) -> repeated error in gmail mail_list x3, options: ask user / stop |
| Why did the report never get written? | Blocked: step 2 waits for step 1's output, which failed |
| Are the agents going in circles? | Hand-off loop tech_lead <-> backend with no output, re-plan limited to one more try |

## Known issues
- Judges only from stored steps; a slow but healthy tool call looks the same as a stuck one until it times out.
