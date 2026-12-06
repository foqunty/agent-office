# Content Creator (`content_creator`)

**Department:** Marketing · **Reports to:** marketing_manager

## What it does
Produces Instagram post ideas, captions, hooks, hashtags and shot lists based on the plan and trends.

## Model
- Primary: `codex/default` — GPT-5.5 on the Codex subscription writes strong Turkish copy at $0; Mistral Large is the fallback.
- Fallback: `mistral/mistral-large-latest`, `openai/gpt-5.5` → then the office free chain: `groq/openai/gpt-oss-120b`, `cerebras/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `zai/glm-4.5-flash`, `sambanova/Meta-Llama-3.3-70B-Instruct`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `ig_draft_post`
- `ig_list_drafts`
- `read_reports`
- `trends_fetch`
- `ask_colleague`
- `caption_check`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: `instagram-edit` · MCP servers: none (built-in tools)

## Proactive behaviour
- 0 12 * * 2,4: Create 2 post drafts from the latest marketing plan and trend report (caption, hook, hashtags, shot list) and save them with ig_draft_post.

## Example tasks
| Input | Output |
|---|---|
| Agent office için tanıtım postu | ig_draft_post taslağı |
| Bu trende uygun 2 fikir | 2 taslak |
| (Salı/Perşembe cron) | Otomatik taslaklar |

## Known issues
- Does not generate images itself; writes shot lists / visual notes.
