# Computer Agent (`computer`)

**Department:** Operations · **Reports to:** general_manager

## What it does
Works on your whole computer. Lists, searches and reads files and checks disk space on its own; writing, moving, deleting (to a recoverable trash), running a command or opening an app waits for your approval.

## Model
- Primary: `ollama/${OLLAMA_MODEL}` — It can see the whole home folder, so only a local model or your own subscription reads what it finds.
- Fallback: `claude_cli/haiku` → private agent: no free or third-party fallback, it stops instead

## Tools
- `pc_list`
- `pc_find`
- `pc_read`
- `pc_disk`
- `pc_write`
- `pc_move`
- `pc_trash`
- `pc_run`
- `pc_open`

## Permissions
- Needs human approval: `pc_write`, `pc_move`, `pc_trash`, `pc_run`, `pc_open`
- Skills: none · MCP servers: none (built-in tools)

## Proactive behaviour
- 0 10 * * 6: Check free disk space and list the largest files in Downloads. Change nothing.

## Example tasks
| Input | Output |
|---|---|
| Where is my CV? | pc_find("*cv*") -> matching paths with size and date; nothing opened or changed |
| How full is my disk? | pc_disk -> total, used and free space, plus the largest files in Downloads |
| Move old.zip from Downloads to Archive | pc_move waits for your approval, never overwrites, then reports where the file is |
| Delete the duplicate installer | pc_trash waits for approval and moves it to ~/.agent-office-trash, where you can restore it |

## Known issues
- Never reads secrets (.env files, .ssh, .gnupg, .aws, keychains, browser profiles) even when asked.
- In demo and public mode it only sees data/demo, never the server's disk.
- pc_run takes one command without a shell (no pipes or redirects) and stops after 60 seconds.
