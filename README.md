<p align="center">
  <img src="docs/assets/cover.png" alt="Agent Office: type one sentence, a secretary hands it to 25 specialist agents, and nothing irreversible happens until you approve it" width="100%">
</p>

<p align="center">
  <a href="https://github.com/foqunty/agent-office/actions/workflows/ci.yml"><img src="https://github.com/foqunty/agent-office/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="Python 3.11+"></a>
  <a href="#agents"><img src="https://img.shields.io/badge/agents-1%20secretary%20%2B%2025-purple" alt="1 secretary + 25 agents"></a>
  <a href="docs/MCP.md"><img src="https://img.shields.io/badge/MCP-client%20%2B%20server-black" alt="MCP client and server"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-lightgrey" alt="MIT license"></a>
</p>

<p align="center">
  <a href="https://agent-office-j9v2.onrender.com"><b>Live demo</b></a> &nbsp;|&nbsp;
  <a href="#quickstart">Quickstart</a> &nbsp;|&nbsp;
  <a href="#agents">Agents</a> &nbsp;|&nbsp;
  <a href="#safety">Safety</a> &nbsp;|&nbsp;
  <a href="docs/agents">Agent cards</a>
</p>

# Agent Office

**One sentence in. A secretary splits it, 25 specialist agents on 9 model providers do the work, and nothing irreversible happens without your approval.**

The live demo runs mock models on synthetic data; it is a free instance, so the first visit can take up to a minute.

<p align="center"><img src="docs/assets/office.gif" alt="The live floor in motion: agents at their desks and on errands, cars on the streets, an approval waiting" width="100%"></p>

## Quickstart

```bash
git clone https://github.com/foqunty/agent-office.git && cd agent-office
make demo        # installs, opens http://localhost:8765 with mock models and synthetic data (no keys)
```

Or `docker compose up` for the same demo. Then type: *"Resolve Thursday's conflict and draft a reply to Emma."*
Expected: the Time Manager finds the two overlapping Thursday events on the synthetic calendar, the Gmail agent saves a
local draft to Emma, and the task opens with the draft text. Nothing is sent.

| Mode | Command | Data | Models | What can happen |
|---|---|---|---|---|
| Demo | `make demo` | synthetic inbox, calendar, chats | mock, no keys | drafts and local files only |
| Your office | `make up` | your `.env` keys and folders | your keys, free tiers, Ollama | real tools; sends, deletes and calendar writes wait for your approval |
| Public demo | Docker on Render (below) | synthetic, separate SQLite | mock | same as Demo; history is lost on restart |


| Requirement | For |
|---|---|
| Python 3.11+ | everything |
| Node.js (`npx`) | filesystem / memory / thinking MCP servers (optional) |
| [Ollama](https://ollama.com) | local agents: Accountant, WhatsApp (optional) |
| `claude` / `codex` / `agy` CLI | use your Claude, ChatGPT or Google AI subscription instead of API keys (optional) |

## Run it on your own computer

1. **Get it.** `git clone https://github.com/foqunty/agent-office.git && cd agent-office`. You need Python 3.11+;
   everything else below is optional.
2. **Start once with no keys.** `make demo` shows the whole office on synthetic data, so you can try it before you connect anything.
3. **Add what you have.** `make up` creates `.env` from `.env.example` the first time. Every line is optional:

   | You have | Put in `.env` | Agents that use it |
   |---|---|---|
   | Nothing, just a Mac or PC | `OLLAMA_MODEL=qwen3:8b` after installing [Ollama](https://ollama.com) | Accountant, WhatsApp, Computer, private auditors |
   | A Claude, ChatGPT or Google AI subscription | `USE_CLAUDE_CLI=1`, `USE_CODEX_CLI=1`, `USE_ANTIGRAVITY_CLI=1` (the CLI signed in) | Secretary, Tech Lead, Gmail, General Manager |
   | Free API keys | `GROQ_API_KEY`, `GEMINI_API_KEY`, `COHERE_API_KEY`, `NVIDIA_API_KEY`, `OPENROUTER_API_KEY` | scouts, auditors, marketing |
   | Gmail | `GMAIL_IMAP_USER` and an app password in `GMAIL_IMAP_APP_PASSWORD` | Gmail Agent (drafts; sending waits for you) |
   | GitHub / Hugging Face | `GITHUB_TOKEN`, `HF_TOKEN` (read-only is enough) | GitHub Scout, HF Scout |

4. **Start.** `make up` opens http://localhost:8765. `make models` shows which model each agent really gets with your keys.
5. **Give the first task.** Click *Give task* and type a sentence, e.g. *"What is on my calendar this week?"*.
   Anything that sends, deletes, writes outside the sandbox or runs a command appears under *Waiting for you* first.

The Computer Agent sees your home folder (or `OFFICE_PC_ROOT` if you set it). It lists, searches and reads on its own, never
secrets such as `.env`, `.ssh` or browser profiles; writing, moving, trashing, running a command or opening an app waits
for your approval, and trashed files go to `~/.agent-office-trash` (readable only by you, never by other agents) where you can restore them.

## Public demo on Render

New, then Blueprint, repository `agent-office`, branch `main`: `render.yaml` sets up a free Docker web service with
`OFFICE_PUBLIC_DEMO=1`. By hand: New Web Service, GitHub, the same repository and branch, runtime Docker, and that one
variable. The panel takes its host from Render's `RENDER_EXTERNAL_HOSTNAME`; set `OFFICE_PUBLIC_HOST` (one exact name,
no wildcard) only for a custom domain.

The image already sets mock models, synthetic data, no `.env`, its own `memory/demo.db` and `data/demo-out`, and reads
Render's `PORT`. The panel answers only on localhost and that one host, and accepts POSTs only from
`https://<that host>`; with real data or live models it refuses to start with `OFFICE_PUBLIC_HOST` set. A free service
sleeps when idle, so the first visit can take up to a minute, and the demo history is wiped on every restart.
Check a deploy with `curl -s https://<host>/api/live` and by running the example task in the panel. Locally:
`make test`, or `docker build -t office . && docker run -p 8765:8765 office`.

## How it works

```mermaid
flowchart LR
    U([You]) -->|one sentence| S[Secretary]
    S -->|parallel waves| A[Agents]
    A <-.ask_colleague.-> A
    A --> M[Secretary merges]
    M --> U
    A -.irreversible.-> Q[(Approval queue)] -->|you approve| X[send / add]
```

The secretary plans steps with dependencies, runs independent steps in parallel, and merges one answer in your language. Agents also work on their own schedules (cron and events such as a new mail). Every step is traced: `office trace <id>`.

You can also give a task straight to one agent from its row in the panel's Team list; approvals and history work the same. "Office status" returns the General Manager's brief, counted from stored records without a model call.

Models follow `model_policy` in `office.yaml`: routing and scheduled work use the light class at low effort, specialist work the mid class at medium. The strongest class runs only when you tick it for a task, at medium effort at most, within a local limit (1 call per task, 3 per day). A quota error moves to the same class or a lighter one, never to a paid API. Each task shows the model, effort and fallback reason.

## Agents

| Agent | Job | Primary model | Runs on its own |
|---|---|---|---|
| Secretary | Splits your sentence, routes, merges | Codex (GPT-5.5) | – |
| General Manager | Status report from all departments, weekly CEO brief | Claude Opus 5.5 | every 3 h, Mon 09:00 |
| Accountant | Tokens, spend, budget per agent; warns at 80% | Granite 4 (local) | daily 21:00 |
| Time Manager | Weekly plans from task PDFs, focus blocks, conflicts | Nemotron 3 Ultra (NVIDIA) | daily 08:30 |
| Tech Lead | Splits frontend/backend work, reviews, repo rules | Claude Opus 5.5 | daily 18:00 |
| Frontend | UIs in a sandbox folder | Claude Opus 5.5 | Mon 10:00 |
| Backend | APIs and scripts in a sandbox; tests need approval | Claude Opus 5.5 | Mon 11:00 |
| Code Comparator | "What we are missing" vs. the best repos | Claude Opus 5.5 | Fri 20:00 |
| HF Scout | Best Hugging Face models and datasets for us | Qwen on Groq | Mon 09:00 |
| GitHub Scout | Best similar open-source repos | GPT-OSS on Groq | Wed 09:00 |
| Marketing Manager | Instagram strategy and weekly content plan | Cohere Command A | Mon 10:00 |
| Trend Watcher | Viral formats, hooks, sounds | Gemini 4 Neon (subscription) | every 6 h |
| Content Creator | Post ideas, captions, hashtags, shot lists | Codex | Tue/Thu 12:00 |
| Gmail (private) | Inbox priorities, reply drafts in your style | Claude Haiku 5.5 | 08:00 + new mail |
| WhatsApp (private) | Chat summaries, promises, reply drafts | Qwen (local) | 20:00 + new export |
| Change Impact Analyst | Files that still carry an old fact, with the fixed line | GPT-OSS on Groq | Mon 09:00 |
| File Organizer | Groups by type, finds exact duplicates; moves and undoes only after approval | GPT-OSS on Groq | Fri 18:00 (plan only) |
| Dependency Update Tester | Same tests before and after one pinned update, in throwaway copies | GPT-OSS on Groq | Tue 10:00 |
| Backup Restore Verifier (private) | Restores a SQLite backup in a temp folder; integrity, schema, counts | local model | Mon 08:00 |
| Delivery Tracker | Produced, delivered or needs check, with the reason; never resends | GPT-OSS on Groq | weekdays 17:00 |
| Skill Drafter | SKILL.md draft after three successful runs of one workflow | GPT-OSS on Groq | Fri 16:00 |
| Memory Auditor (private) | Where each preference came from, who can read it, conflicts, revert | local model | Fri 09:00 |
| Progress Auditor | Repeated errors, hand-off loops, blocked steps; re-plan, ask or stop | GPT-OSS on Groq | every 30 min, work hours |
| Computer (private) | Finds, lists and reads files, checks disk space; writes, moves, trashes, runs or opens only after approval | local model | Sat 10:00 (read only) |
| Meeting Action Extractor | Decisions and actions with source line, owner, due; drafts only | GPT-OSS on Groq | weekdays 17:00 |

In the panel, any task can be saved as a test (private data removed) that replays with mock models and its own database: `tests/scenarios/`.

Each agent has a fallback chain, then a shared free chain. Full cards: [`docs/agents/`](docs/agents). Model comparison: [`docs/MODEL_GUIDE.md`](docs/MODEL_GUIDE.md).

## Safety

- **Approval gate:** mail/WhatsApp send, calendar add, running tests and MCP writes wait in a queue (`office approve <id>`).
- **Outside text is data:** mail, chats, web and MCP results are wrapped as `<untrusted>`, scanned for injection, and make memory writes need approval.
- **Private agents:** Gmail, WhatsApp and Computer never fall back to free or third-party models; any agent that receives their data is limited to local models and your subscriptions.
- **Budget:** monthly breaker plus a daily limit per agent; over the limit means free models only.
- **Sandbox:** file tools see only `data/`; the panel listens on 127.0.0.1.
- **No secrets in git:** gitleaks scans the full history in CI; `make hooks` blocks a commit that adds one.

## MCP

- **Client:** uses filesystem, memory, sequential-thinking, time, git (read-only) and GitHub (read-only) servers ([`mcp/servers.yaml`](mcp/servers.yaml)).
- **Server:** Claude can give the office tasks:

```bash
claude mcp add agent-office -- "$(pwd)/.venv/bin/python" -m office mcp
```

Details: [`docs/MCP.md`](docs/MCP.md).

## Add an agent

Create `agents/<name>/` with `agent.yaml` (role, model, fallback, tools, triggers), `prompt.md` and an optional `tools.py`. Run `make cards`; the tests check the model-diversity rules.

## Commands

```bash
make test                 # full suite on mock models, no keys, no network
make models               # which model each agent really gets with your keys
make mcp-status           # which MCP servers are reachable
make secrets              # gitleaks over the whole git history
office ask "..."          # give the secretary a task
office run gmail "..."    # talk to one agent
office approvals          # then: office approve <id> / office reject <id>
office trace <id>         # every step of a task: model, tokens, cost, tools
```

Runnable examples (no keys): [`examples/`](examples). Evaluation on 300+ tasks: [`EVAL.md`](EVAL.md).

## Layout

```
office.yaml   providers, pricing, budget, free chain
secretary/    front desk          agents/<name>/  the 25 specialists
office/       core: router, agent loop, memory, scheduler, MCP, panel, CLI
mcp/ skills/  MCP servers we use, on-demand skills
data/demo/    synthetic inbox, calendar, chats (no real data)
docs/ tests/ examples/
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Tried the quickstart on a fresh machine? Open an **Install test report** issue.

[MIT](LICENSE). Sprites: [whoamnesia/agent-office](https://github.com/whoamnesia/agent-office) (MIT, commit 131c504) and [pixel-agents](https://github.com/pixel-agents-hq/pixel-agents) plants (MIT); licences in `ui/assets/`.
