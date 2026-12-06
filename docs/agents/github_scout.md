# GitHub Scout (`github_scout`)

**Department:** R&D · **Reports to:** code_comparator

## What it does
Finds the best open-source repos similar to our projects and extracts what makes them good.

## Model
- Primary: `groq/openai/gpt-oss-120b` — Free, fast, good at tool calls; GitHub searches are many small steps.
- Fallback: `gemini/gemini-3.5-flash-lite` → then the office free chain: `groq/openai/gpt-oss-120b`, `cerebras/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `zai/glm-4.5-flash`, `sambanova/Meta-Llama-3.3-70B-Instruct`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `gh_search_repos`
- `gh_repo_info`
- `gh_readme`
- `gh_tree`
- `write_report`
- `ask_colleague`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: `repo-karsilastirma` · MCP servers: `github`

## Proactive behaviour
- 0 9 * * 3: Find 5 highly starred repos similar to our agent office / workspace projects, note their best practices, save with write_report.

## Example tasks
| Input | Output |
|---|---|
| Multi-agent ofis repoları bul | 5 repo + öne çıkan pratikler |
| Pomodoro app için iyi örnekler | gh_search_repos + özet |
| (Çarşamba cron) | Haftalık repo keşif raporu |

## Known issues
- Unauthenticated GitHub API: 10 searches/min; set GITHUB_TOKEN.
