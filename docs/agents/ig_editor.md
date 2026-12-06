# Instagram Editor & Publisher (`ig_editor`)

**Department:** Marketing · **Reports to:** marketing_manager

## What it does
Turns drafts into a polished edit (9:16 crop, trim, captions via ffmpeg) and publishes after approval.

## Model
- Primary: `gemini/gemini-3.8-flash` — Gemini 3.8 Flash: multimodal (judges images/video) and fast, on the free Gemini API tier. Gemini CLI is not usable with personal Google accounts any more, so the API key is used.
- Fallback: `gemini/gemini-flash-latest`, `ollama/gemma4:12b` → then the office free chain: `groq/openai/gpt-oss-120b`, `cerebras/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `zai/glm-4.5-flash`, `sambanova/Meta-Llama-3.3-70B-Instruct`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `ig_list_drafts`
- `video_edit`
- `ig_draft_post`
- `ig_publish`
- `read_reports`
- `ask_colleague`

## Permissions
- Needs human approval: `ig_publish`
- Skills: `instagram-edit` · MCP servers: none (built-in tools)

## Proactive behaviour
- 0 19 * * *: Prepare tomorrow's post: pick the best draft, apply the trend report, render the edit if media exists, and request approval to publish.

## Example tasks
| Input | Output |
|---|---|
| Bu videoyu reels formatına getir | video_edit → 9:16 render |
| Yarınki postu hazırla | Taslak seçimi + onay isteği |
| Postu at | ig_publish → onay bekliyor |

## Known issues
- Publishing needs an Instagram Business account, a Graph API token and a public media URL.
