# Skill Drafter (`skill_drafter`)

**Department:** R&D · **Reports to:** tech_lead

## What it does
When the same verified workflow has succeeded three times, drafts a SKILL.md from the steps it used, skips workflows that already have a skill, strips private data, and activates it only with your approval.

## Model
- Primary: `groq/openai/gpt-oss-120b` — Free model; counting and comparing workflows is plain Python, the model may polish the wording.
- Fallback: `ollama/${OLLAMA_MODEL}` → then the office free chain: `groq/openai/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `skill_candidates`
- `skill_activate`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: none · MCP servers: none (built-in tools)

## Proactive behaviour
- 0 16 * * 5: Look for workflows that succeeded three times this week and draft skills for new ones.

## Example tasks
| Input | Output |
|---|---|
| Any workflow worth a skill? | skill_candidates -> drafts for signatures seen 3 times in done tasks |
| Activate the mail-triage draft | skill_activate('mail-triage') waits for approval, then writes skills/mail-triage/SKILL.md |
| Why no draft for weekly report? | That signature already matches skills/haftalik-rapor |

## Known issues
- A workflow is the ordered list of agents and tool names; two tasks that reach the same result differently count as different workflows.
