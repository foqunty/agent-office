# WhatsApp Agent (`whatsapp`)

**Department:** Communication · **Reports to:** secretary

## What it does
Reads WhatsApp chats (exports), summarises, catches promises and unanswered questions, drafts replies; sends only after approval.

## Model
- Primary: `ollama/${OLLAMA_MODEL}` — Personal chats stay on the Mac: local Qwen3.5 9B first, the Claude subscription as fallback. No free cloud tiers (private: true).
- Fallback: `claude_cli/haiku` → private agent: no free or third-party fallback, it stops instead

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
| Is anyone waiting for a reply on WhatsApp? | wa_list_chats + wa_read_chat → unanswered questions |
| Add the promises I made in the group to reminders | add_reminder (Wednesday: quickstart link) |
| Tell Murat 'link is coming' | wa_send → waits for approval |

## Known issues
- Reads exported chats, not live WhatsApp (live reading needs unofficial clients that break WhatsApp's terms).
- Sending needs a WhatsApp Business Cloud API number (test number can message up to 5 verified recipients).
