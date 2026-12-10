# Backup Restore Verifier (`backup_verifier`)

**Department:** Security · **Reports to:** security_officer

## What it does
Restores a SQLite backup of the office memory into a temporary folder and checks integrity, schema and that tasks, approvals and settings can be read; never writes to the live database.

## Model
- Primary: `ollama/${OLLAMA_MODEL}` — The backup holds private memory, so only local or subscription models may read the report.
- Fallback: `claude_cli/haiku` → private agent: no free or third-party fallback, it stops instead

## Tools
- `backup_verify`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: none · MCP servers: none (built-in tools)

## Proactive behaviour
- 0 8 * * 1: Verify the newest backup in memory/backups and report its date, checks and record counts.

## Example tasks
| Input | Output |
|---|---|
| Is memory/backups/office-2026-12-01.db usable? | backup_verify -> integrity ok, schema matches, 42 tasks, 7 approvals, 5 settings, backup date |
| Check the newest backup | The same report for the newest file in memory/backups |
| The backup file is half the usual size, is it broken? | integrity_check result and which tables could not be read |

## Known issues
- Checks readability and schema, not whether the data is the latest you wanted.
