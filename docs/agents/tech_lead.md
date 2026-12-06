# Tech Lead (`tech_lead`)

**Department:** Software · **Reports to:** general_manager

## What it does
Splits software work between frontend and backend, defines the API contract, reviews results, checks repo health and commit rules.

## Model
- Primary: `claude_cli/claude-opus-5-5` — Claude Opus 5.5 leads all code work (architecture, API contracts, reviews) on the Claude subscription; Codex is the fallback.
- Fallback: `codex/default`, `deepseek/deepseek-v4-pro` → then the office free chain: `groq/openai/gpt-oss-120b`, `cerebras/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `zai/glm-4.5-flash`, `sambanova/Meta-Llama-3.3-70B-Instruct`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `repo_scan`
- `commit_rules`
- `fs_list`
- `fs_read`
- `write_report`
- `add_reminder`
- `ask_colleague`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: none · MCP servers: `filesystem`, `thinking`, `github`, `git`

## Proactive behaviour
- 0 18 * * *: Check commit rules and repo health for the projects in data/workspace and the office repo itself. Warn if no commit today would break the 3-day rule.

## Example tasks
| Input | Output |
|---|---|
| Pomodoro uygulamasına istatistik sayfası ekle | API sözleşmesi + frontend/backend alt görevleri |
| Commit kurallarına uyuyor muyum? | commit_rules sonucu |
| Repoda anahtar sızmış mı? | repo_scan possible_leaked_keys_in |

## Known issues
- Cannot run the app; relies on scans and coder reports.
