# Memory Auditor (`memory_auditor`)

**Department:** Security · **Reports to:** security_officer

## What it does
Shows where each stored preference came from, in which task, its scope and which agents can read it; flags conflicts, keeps version history and reverts only with your approval.

## Model
- Primary: `ollama/${OLLAMA_MODEL}` — Preferences can hold private details, so only local or subscription models read them.
- Fallback: `claude_cli/haiku` → private agent: no free or third-party fallback, it stops instead

## Tools
- `memory_audit`
- `memory_revert`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: none · MCP servers: none (built-in tools)

## Proactive behaviour
- 0 9 * * 5: Audit stored preferences: unknown sources, conflicts and private items visible too widely.

## Example tasks
| Input | Output |
|---|---|
| Where does 'no meetings Monday' come from? | memory_audit -> source agent, task, scope, readable by |
| Do any preferences contradict each other? | Conflicts: same key in different spellings with different values |
| Put the tone preference back to the old value | memory_revert('tone', <version>) after approval |

## Known issues
- Older rows saved before source tracking show the source as unknown; it is never guessed.
