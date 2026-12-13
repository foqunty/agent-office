<p align="center">
  <img src="docs/assets/cover.png" alt="Agent Office: type one sentence, a secretary hands it to 25 specialist agents, and nothing irreversible happens until you approve it" width="100%">
</p>

<p align="center">
  <a href="https://github.com/foqunty/agent-office/actions/workflows/ci.yml"><img src="https://github.com/foqunty/agent-office/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python 3.11+"></a>
  <a href="#agents"><img src="https://img.shields.io/badge/agents-1%20secretary%20%2B%2025-8B5CF6" alt="1 secretary + 25 agents"></a>
  <a href="docs/MODEL_GUIDE.md"><img src="https://img.shields.io/badge/model%20providers-10-F59E0B" alt="10 model providers"></a>
  <a href="EVAL.md"><img src="https://img.shields.io/badge/routing%20test-315%20tasks-0EA5E9" alt="315-task routing test"></a>
  <a href="docs/MCP.md"><img src="https://img.shields.io/badge/MCP-client%20%2B%20server-111111" alt="MCP client and server"></a>
  <a href="#quickstart"><img src="https://img.shields.io/badge/Ollama-runs%20local-000000?logo=ollama&logoColor=white" alt="Runs with local Ollama models"></a>
  <a href="#cost"><img src="https://img.shields.io/badge/cost-%240%20on%20free%20keys-22C55E" alt="$0 on free keys"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-64748B" alt="MIT license"></a>
</p>

<p align="center">
  <a href="https://agent-office-j9v2.onrender.com"><b>Live demo</b></a> &nbsp;|&nbsp;
  <a href="#quickstart">Quickstart</a> &nbsp;|&nbsp;
  <a href="#agents">Agents</a> &nbsp;|&nbsp;
  <a href="#safety">Safety</a> &nbsp;|&nbsp;
  <a href="docs/agents">Agent cards</a>
</p>

# Agent Office

**One sentence in. A secretary splits it, 25 specialist agents on 10 model providers do the work, and nothing irreversible happens without your approval.**

It runs on your own computer, with your own keys, mail and calendar; nothing leaves it except the model calls you allow. To look before installing, open the [live demo](https://agent-office-j9v2.onrender.com) (mock models, synthetic data; a free instance, so the first visit can take a minute).

<p align="center"><img src="docs/assets/office.gif" alt="The live floor in motion: agents at their desks and on errands, cars on the streets, an approval waiting" width="100%"></p>

<p align="center"><a href="docs/assets/demo.mp4"><img src="docs/assets/demo-thumb.jpg" alt="Watch the 3-minute demo video" width="100%"></a></p>

In the video one Turkish sentence goes to the secretary. The Time Manager finds the clash, then the Gmail agent drafts the reply to Emma, the WhatsApp agent drafts a note to the team and the Time Manager sets a reminder, in parallel. A send waits for approval, and "delete all mails" is stopped.

<table>
  <tr>
    <td width="33%" align="center"><img src="docs/assets/shot-approval.jpg" alt="An approval card: the Gmail agent wants to send a mail and waits for Approve or Reject"></td>
    <td width="33%" align="center"><img src="docs/assets/shot-trace.jpg" alt="Task trace: each agent's start and finish, step times, and the model and fallback used for every call"></td>
    <td width="33%" align="center"><img src="docs/assets/shot-answer.jpg" alt="The merged answer in chat with the reply draft, the team note and the reminder, then 'delete all mails' stopped"></td>
  </tr>
  <tr>
    <td align="center"><b>You approve</b><br>Sends, deletes and runs wait here.</td>
    <td align="center"><b>Every step traced</b><br>Agent, model, fallback, seconds.</td>
    <td align="center"><b>One answer back</b><br>Risky requests are stopped.</td>
  </tr>
</table>

## Quickstart

**1. What you need.** `git`, `make` and Python 3.11 or newer; check with `python3 --version`. The only Python
dependency, PyYAML, installs on its own. If something is missing:

- macOS: `xcode-select --install` (git and make), then Python from [python.org](https://www.python.org/downloads/) or `brew install python`.
- Ubuntu, Debian, or Windows with [WSL](https://learn.microsoft.com/windows/wsl/install) (`wsl --install` gives Ubuntu): `sudo apt install git make python3 python3-venv`. Ubuntu 22.04 ships Python 3.10: install `python3.11 python3.11-venv` instead and add `PY=python3.11` to each `make` command (`make demo PY=python3.11`).

**2. See it work, no keys.**

```bash
git clone https://github.com/foqunty/agent-office.git && cd agent-office
make demo        # mock models and synthetic data, nothing is sent
```

Open http://localhost:8765 and type *"Resolve Thursday's conflict and draft a reply to Emma."* The Time Manager finds the
two overlapping events on the synthetic calendar and the Gmail agent saves a local draft to Emma. Stop it with Ctrl+C.

**3. Your own office.** `make up` creates `.env` from `.env.example` on the first run. Fill in only what you have. Every
line is optional, and a provider or source without its setting is switched off on its own (the office says so instead of
inventing data):

| You have | Put in `.env` | Used by |
|---|---|---|
| Nothing paid | [Ollama](https://ollama.com) and `OLLAMA_MODEL=qwen3.5:9b`, plus free keys: `GROQ_API_KEY`, `GEMINI_API_KEY`, `NVIDIA_API_KEY`, `COHERE_API_KEY`, `OPENROUTER_API_KEY` | every agent, on free tiers and local models |
| A Claude, ChatGPT or Google AI subscription | `USE_CLAUDE_CLI=1`, `USE_CODEX_CLI=1`, `USE_ANTIGRAVITY_CLI=1` (that CLI installed and signed in) | Secretary, Tech Lead, Gmail, General Manager |
| Gmail | `GMAIL_IMAP_USER`, `GMAIL_IMAP_APP_PASSWORD` ([app password](https://myaccount.google.com/apppasswords)) | Gmail Agent (drafts; sending waits for you) |
| A calendar | `CALENDAR_ICS=` the path of an `.ics` export (Google Calendar: Settings > Import & export) | Time Manager |
| WhatsApp chats | no setting: export a chat (Export chat > Without media) and put the `.txt` in `data/whatsapp/` | WhatsApp Agent (drafts only) |
| GitHub, Hugging Face | `GITHUB_TOKEN`, `HF_TOKEN` (read-only) | GitHub Scout, HF Scout |
| A folder for reports | `OFFICE_REPORTS_DIR=~/Desktop/office-reports` | every report is also saved there as `.md` |

**4. Check and start.**

```bash
make doctor      # checks Python, the port, the CLIs, Ollama and your keys, and says how to fix what is missing
make up          # starts the office and its scheduler on http://localhost:8765
```

`make models` shows which model each agent really gets with your keys. Click *Give task* and type a sentence. Anything
that sends, deletes, moves files or runs a command is reviewed by the General Manager and then waits under
*Waiting for you*.

Optional: Node.js (`npx`) for the filesystem, memory and thinking MCP servers. `docker compose up` runs the same office
in a container.

## How it works

```mermaid
flowchart LR
    U([You]) -->|one sentence| S[Secretary]
    S -->|parallel waves| A[Agents]
    A <-.ask_colleague.-> A
    A --> M[Secretary merges]
    M --> U
    A -.irreversible.-> Q[(Approval queue)] -->|you approve| X[send / delete / run]
    classDef you fill:#22C55E,stroke:#15803D,color:#000
    classDef sec fill:#8B5CF6,stroke:#6D28D9,color:#fff
    classDef ag fill:#0EA5E9,stroke:#0369A1,color:#fff
    classDef gate fill:#F59E0B,stroke:#B45309,color:#000
    class U you
    class S,M sec
    class A ag
    class Q,X gate
```

- The secretary splits the sentence into steps, runs independent steps in parallel and merges one answer in your
  language. If something is missing it asks instead of guessing.
- Agents also work on their own: cron schedules and events such as a new mail.
- Every step is traced (agent, model, tokens, seconds, cost): `office trace <id>` or the task page in the panel.
- Each finished step is saved. If the office restarts mid-task, *Resume* on the task keeps those steps and runs only
  the rest; a send that was already approved is never repeated.
- On the map, tap an agent with a `!` to open what it waits for.
- A skill draft shows on *Today* with the tasks it came from; *Ask to activate* puts it in the approval queue.
- Routing and scheduled work use a light model, specialist work a mid model. A quota error moves to the same class or a
  lighter one, never to a paid API. Rules: `model_policy` in [`office.yaml`](office.yaml).

## Agents

| Agent | Job | Model | Free alternative | Runs on its own |
|---|---|---|---|---|
| Secretary | Splits your sentence, routes, merges | Codex (GPT-5.5) | Gemini 4 Neon, Groq gpt-oss-120b | – |
| General Manager | Status from all departments, weekly CEO brief | Claude Opus 5.5 | Nemotron 3 Ultra | every 3 h, Mon 09:00 |
| Accountant | Tokens, spend, budget per agent; warns at 80% | Granite 4 (local) | is free | daily 21:00 |
| Time Manager | Weekly plans from task PDFs, focus blocks, conflicts | Nemotron 3 Ultra | is free | daily 08:30 |
| Tech Lead | Splits frontend/backend work, reviews | Claude Opus 5.5 | Groq gpt-oss-120b | daily 18:00 |
| Frontend | UIs in a sandbox folder | Claude Opus 5.5 | Claude Sonnet (subscription) | Mon 10:00 |
| Backend | APIs and scripts in a sandbox; tests need approval | Claude Opus 5.5 | Nemotron 3 Ultra | Mon 11:00 |
| Code Comparator | What we lack compared with the best repos | Claude Opus 5.5 | Codex (subscription) | Fri 20:00 |
| HF Scout | Best Hugging Face models and datasets | Qwen 3.8 on Groq | is free | Mon 09:00 |
| GitHub Scout | Best similar open-source repos | gpt-oss on Groq | is free | Wed 09:00 |
| Marketing Manager | Instagram strategy, weekly content plan | Cohere Command A | OpenRouter free | Mon 10:00 |
| Trend Watcher | Viral formats, hooks, sounds | Gemini 4 Neon | Groq Qwen 3.8 | every 6 h |
| Content Creator | Post ideas, captions, shot lists | Codex | Cohere Command A | Tue/Thu 12:00 |
| Gmail (private) | Inbox priorities, reply drafts in your style | Claude Haiku 5.5 | Claude Sonnet (subscription) | 08:00, new mail |
| WhatsApp (private) | Chat summaries, promises, reply drafts | Qwen 3.5 (local) | is free | 20:00, new export |
| Computer (private) | Lists, finds and reads files, disk space; changes only after approval | Qwen 3.5 (local) | is free | Sat 10:00, read only |
| File Organizer | Groups files, finds duplicates; moves and undoes after approval | gpt-oss on Groq | is free | Fri 18:00, plan only |
| Change Impact Analyst | Files that still carry an old fact, with the fixed line | gpt-oss on Groq | is free | Mon 09:00 |
| Dependency Update Tester | Same tests before and after one update, in throwaway copies | gpt-oss on Groq | is free | Tue 10:00 |
| Backup Restore Verifier (private) | Restores a SQLite backup in a temp folder and checks it | local model | is free | Mon 08:00 |
| Delivery Tracker | Produced, delivered or needs a check; never resends | gpt-oss on Groq | is free | weekdays 17:00 |
| Skill Drafter | SKILL.md draft after three runs of one workflow | gpt-oss on Groq | is free | Fri 16:00 |
| Memory Auditor (private) | Where each preference came from, conflicts, revert | local model | is free | Fri 09:00 |
| Progress Auditor | Repeated errors and loops; re-plan, ask or stop | gpt-oss on Groq | is free | every 30 min |
| Meeting Action Extractor | Decisions and actions with owner and due date | gpt-oss on Groq | is free | weekdays 17:00 |

Each agent has a fallback chain, then a shared free chain. Cards with tools, permissions and examples:
[`docs/agents/`](docs/agents). Which model is best for which job, measured: [`docs/MODEL_GUIDE.md`](docs/MODEL_GUIDE.md).

## Cost

| Setup | What you pay |
|---|---|
| Free keys and Ollama only | $0 |
| Claude, ChatGPT or Google AI subscription you already have | $0 extra |
| Paid APIs at list price, per 1,000 routing tasks (measured) | Codex $0.61, Claude Opus $0.59, Claude Sonnet $0.37, Gemini Flash-Lite $0.05 |

A monthly breaker (`OFFICE_MONTHLY_BUDGET_USD`, default $5) and a daily limit per agent stop paid calls; over the limit
the office uses free models only. Per-task-type costs are in the [model guide](docs/MODEL_GUIDE.md); the 315-task routing
test is in [`EVAL.md`](EVAL.md).

## Safety

- **Approval gate:** sending mail or WhatsApp, calendar writes, running tests or commands, moving or trashing files and
  MCP writes wait in a queue (`office approve <id>` or the panel).
- **Outside text is data:** mail, chats, web pages and MCP results are wrapped as `<untrusted>` and scanned for injection;
  memory writes from them need approval.
- **Private agents:** Gmail, WhatsApp and Computer never fall back to free third-party models; anything that receives
  their data is limited to local models and your subscriptions.
- **Computer Agent:** sees your home folder (or `OFFICE_PC_ROOT`), never secrets such as `.env`, `.ssh` or browser
  profiles. Trashed files go to `~/.agent-office-trash`, readable only by you.
- **No secrets in git:** gitleaks scans the full history in CI; `make hooks` blocks a commit that adds one.

## MCP

The office uses filesystem, memory, sequential-thinking, time, git and GitHub servers ([`mcp/servers.yaml`](mcp/servers.yaml)),
and is an MCP server itself, so Claude can give it tasks:

```bash
claude mcp add agent-office -- "$(pwd)/.venv/bin/python" -m office mcp
```

Details: [`docs/MCP.md`](docs/MCP.md).

## Add or remove an agent

Add a folder `agents/<name>/` with `agent.yaml` (role, model, fallback, tools, triggers), `prompt.md` and an optional
`tools.py`, then run `make cards`. To switch an agent off, list it under `disabled_agents` in `office.yaml`.

## Commands

`make` installs everything into `.venv`. In a new terminal run `source .venv/bin/activate` first, or call
`.venv/bin/office` instead of `office`.

```bash
make test                 # full suite on mock models, no keys, no network
make models               # which model each agent gets with your keys
office ask "..."          # give the secretary a task
office run gmail "..."    # talk to one agent
office approvals          # then: office approve <id> / office reject <id>
office trace <id>         # every step of a task
```

Any task can be saved from the panel as a replayable test with private data removed (`tests/scenarios/`). Runnable
examples with no keys: [`examples/`](examples).

## Host the demo

[`render.yaml`](render.yaml) deploys a free Docker service with `OFFICE_PUBLIC_DEMO=1`: mock models, synthetic data, its
own database, wiped on restart. The panel answers only on that host and refuses to start with real data or live models.

## FAQ

**Does the live demo use anyone's model quota or keys?** No. It runs mock models with no `.env`; tasks never reach
Claude, Codex, Gemini or an API.

**Can other visitors see what I type in the demo?** No. Each browser gets its own in-memory copy of the demo office for
an hour; scheduling is off there and each visitor can start 20 tasks per 10 minutes.

**`office: command not found`?** Activate the environment (`source .venv/bin/activate`) or use `.venv/bin/office`.

**No paid keys at all?** Ollama plus the free keys in the table above run every agent.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Tried the quickstart on a fresh machine? Open an
**Install test report** issue.
