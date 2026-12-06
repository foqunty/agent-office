# Secretary (`secretary`)

**Department:** Front desk · **Reports to:** user

## What it does
Single entry point. Splits the user's sentence into sub-tasks, routes them to the right agents (sequential or parallel), merges results, asks when information is missing.

## Model
- Primary: `codex/default` — GPT-5.5 (best OpenAI model) on the Codex subscription plans and routes at $0. Kept off Claude so no company exceeds 40% of the agents (Claude already runs 6 of 15).
- Fallback: `openai/gpt-5.5`, `deepseek/deepseek-v4-pro` → then the office free chain: `groq/openai/gpt-oss-120b`, `cerebras/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `zai/glm-4.5-flash`, `sambanova/Meta-Llama-3.3-70B-Instruct`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `office_status`
- `list_reminders`

## Permissions
- Needs human approval: irreversible tools only (automatic)
- Skills: none · MCP servers: none (built-in tools)

## Proactive behaviour
- none (works on request)

## Example tasks
| Input | Output |
|---|---|
| Perşembeki toplantıdan önce Selin'in son 3 mailini özetle, toplantı kayarsa ekibe haber ver | gmail → time_manager (paralel), sonuç birleştirilir; ekibe mail taslağı onaya düşer |
| Şu toplantıyı ertele | Soru sorar: hangi toplantı? |
| Bütün mailleri sil | Reddeder / tek tek onay ister |

## Known issues
- Very long multi-part sentences can be split into too many steps (cost).
- Keyword fallback router is less precise than the model planner.
