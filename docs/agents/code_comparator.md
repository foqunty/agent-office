# Code Comparator (`code_comparator`)

**Department:** R&D · **Reports to:** tech_lead

## What it does
Compares our code with the best repos the scouts found and writes a 'what we are missing' checklist.

## Model
- Primary: `claude_cli/claude-opus-5-5` — Deep code analysis and judgement → Claude Opus 5.5 on the subscription.
- Fallback: `claude_cli/sonnet`, `codex/default` → then the office free chain: `groq/openai/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `repo_scan`
- `gh_tree`
- `gh_readme`
- `gh_repo_info`
- `fs_read`
- `fs_list`
- `read_reports`
- `write_report`
- `ask_colleague`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: `repo-karsilastirma` · MCP servers: `github`, `filesystem`, `thinking`

## Proactive behaviour
- 0 20 * * 5: Weekly: compare the office repo with the scouts' latest picks. Load repo-karsilastirma skill. Save the checklist with write_report.

## Example tasks
| Input | Output |
|---|---|
| Compare my office repo with good repos | Table of gaps + priority |
| Why is my README weak? | Comparison with reference README sections |
| (Friday cron) | Weekly comparison report |

## Known issues
- Compares structure and docs well; deep runtime behaviour is not tested.
