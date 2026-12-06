# WhatsApp Agent (`whatsapp`)

**Department:** Communication · **Reports to:** secretary

## What it does
Reads WhatsApp chats (exports), summarises, catches promises and unanswered questions, drafts replies; sends only after approval.

## Model
- Primary: `ollama/${OLLAMA_MODEL}` — Personal chats stay on the Mac: local Qwen3.5 9B first, the Claude subscription as fallback. No free cloud tiers (private: true).
- Fallback: `claude_cli/default` → then the office free chain: `groq/openai/gpt-oss-120b`, `cerebras/gpt-oss-120b`, `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, `cloudflare/@cf/openai/gpt-oss-120b`, `zai/glm-4.5-flash`, `sambanova/Meta-Llama-3.3-70B-Instruct`, `gemini/gemini-3.5-flash-lite`, `openrouter/openrouter/free`, `ollama/${OLLAMA_MODEL}`, `ollama/granite4:7b-a1b-h`

## Tools
- `wa_list_chats`
- `wa_read_chat`
- `wa_draft_reply`
- `wa_send`
- `add_reminder`
- `list_reminders`
- `ask_colleague`

## Permissions
- Needs human approval: `wa_send`
- Skills: none · MCP servers: `memory`

## Proactive behaviour
- 0 20 * * *: Evening WhatsApp digest: unanswered questions, promises I made (create reminders), important dates.
- new_whatsapp: A new chat export was added to data/whatsapp. Summarise it and list open promises.

## Example tasks
| Input | Output |
|---|---|
| WhatsApp'ta cevap bekleyen var mı? | wa_list_chats + wa_read_chat → cevapsız sorular |
| Gruba verdiğim sözleri hatırlatıcıya ekle | add_reminder (Çarşamba: quickstart linki) |
| Murat'a 'link geliyor' yaz | wa_send → onay bekliyor |

## Known issues
- Reads exported chats, not live WhatsApp (live reading needs unofficial clients that break WhatsApp's terms).
- Sending needs a WhatsApp Business Cloud API number (test number can message up to 5 verified recipients).
