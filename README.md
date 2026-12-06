<div align="center">

# Agent Office

**Say one sentence. A secretary splits it up, 14 specialists on 14 providers do the work, and you approve anything that can't be undone.**

[![CI](https://img.shields.io/badge/CI-mock%20tests-brightgreen)](#tests--evaluation)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](pyproject.toml)
[![Agents](https://img.shields.io/badge/agents-1%20secretary%20%2B%2015-purple)](#meet-the-staff)
[![Models](https://img.shields.io/badge/models-25%20across%2014%20providers-orange)](#who-pays-for-what)
[![MCP](https://img.shields.io/badge/MCP-client%20%2B%20server-black)](docs/MCP.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-lightgrey)](LICENSE)

[Quickstart](#quickstart-5-minutes) · [Staff](#meet-the-staff) · [A day at the office](#a-day-at-the-office) · [House rules](#house-rules-safety) · [Costs](#who-pays-for-what) · [MCP](#plug-the-office-into-claude) · [FAQ](#faq)

<!-- demo GIF / 3-minute video goes here: docs/assets/demo.gif -->

</div>

---

## Why this is not another agent framework

Most multi-agent repos give you **building blocks** (roles, crews, graphs). Agent Office is the opposite: it's a **finished office you move into**. The staff, their schedules, their budgets and their house rules are already there, and you change them by editing YAML.

| | Typical multi-agent framework | **Agent Office** |
|---|---|---|
| Unit of work | You write the crew / graph | You write **one sentence** |
| Models | Usually one provider | **Every agent picks its own model**, 25 models on 14 providers, with fallback chains |
| Initiative | Runs when called | **Proactive**: cron and event triggers (new mail, new trend, new task PDF, new WhatsApp export) |
| Risky actions | Up to you | **Hard approval gate** for send / delete / calendar / run tests |
| Cost | Pay per token | Mostly **$0 at the margin**: subscriptions (Claude, Codex) + free tiers + local Ollama, with a monthly breaker |
| Interface | Python API | CLI, web panel, **and an MCP server** so Claude can hand the office tasks |

## Quickstart (5 minutes)

```bash
git clone https://github.com/foqunty/agents-workflow.git && cd agents-workflow
make demo          # creates .venv, installs, copies .env.example → .env, opens the panel with synthetic data
```

Prefer Docker? `docker compose up` starts the same demo office (mock models, synthetic data, no keys) on
http://localhost:8765, published on your machine only.

Open **http://localhost:8765** and type, for example:

> *Perşembe günkü çakışmayı çöz, Selin'e cevap taslağı hazırla ve bu haftanın Instagram planını çıkar.*
> (Fix Thursday's calendar clash, draft a reply to Selin, and make this week's Instagram plan.)

No keys? It still works: `OFFICE_MOCK=1 make up` runs every agent on a deterministic mock model.
With keys: add whichever you have to `.env` (all optional) and check what each agent will **really** use:

```bash
make models        # [ok] = primary model reachable, [fallback] = using a fallback, [none] = nothing reachable
```

| Requirement | Needed for |
|---|---|
| Python 3.11+ | everything |
| Node.js (`npx`) | the filesystem / memory / sequential-thinking MCP servers (optional) |
| `make mcp-extras` | the official Python time and git MCP servers (optional) |
| [Ollama](https://ollama.com) | local agents (accountant, WhatsApp) – `ollama pull qwen3.5:9b granite4:7b-a1b-h` |
| `claude` / `codex` CLIs, logged in | using your **subscriptions** instead of API keys (`USE_CLAUDE_CLI=1`, `USE_CODEX_CLI=1`) |

## How one sentence travels

```mermaid
flowchart LR
    U([You]) -->|one sentence| S[Secretary<br/>planner]
    S -->|vague?| C{{asks 1 question}}
    S -->|risky?| G{{approval gate}}
    S -->|plan: steps + dependencies| W1
    subgraph W1[Wave 1 · parallel]
        A1[Gmail] & A2[Time Manager] & A3[Trend Watcher]
    end
    subgraph W2[Wave 2 · needs wave 1]
        B1[Marketing Manager]
    end
    W1 --> W2 --> M[Secretary<br/>merge, in your language]
    A1 <-.ask_colleague.-> A2
    M --> U
    M -.irreversible actions.-> AP[(Approvals<br/>queue)]
    AP -->|you click approve| X[send / add]
```

1. **Plan.** The secretary turns your sentence into JSON steps with dependencies. If the planner model fails, a keyword router takes over.
2. **Run in waves.** Steps without dependencies run in parallel. Each agent gets your original sentence plus its own sub-task.
3. **Collaborate.** Agents can `ask_colleague` inside their team. For example, Gmail asks Time Manager whether Thursday at 14:30 is free. Depth is capped at 2.
4. **Merge.** One answer in the language you wrote in, plus a list of anything waiting for your approval.

Every step is traced (model, tokens, cost, tool calls): `office trace <task_id>`.

## Meet the staff

```mermaid
flowchart TB
    SEC[Secretary] --> GM[General Manager]
    GM --> MGT[Management]
    GM --> SW[Software]
    GM --> RD[R&D]
    GM --> MK[Marketing]
    GM --> CM[Communication]
    MGT --- ACC[Accountant] & TM[Time Manager]
    SW --- TL[Tech Lead] --- FE[Frontend] & BE[Backend]
    RD --- HF[HF Scout] & GH[GitHub Scout] & CC[Code Comparator]
    MK --- MM[Marketing Mgr] --- TW[Trend Watcher] & CT[Content Creator]
    CM --- GMAIL["Gmail (private)"] & WA["WhatsApp (private)"]
```

### What each agent does

| Agent | Main job |
|---|---|
| Secretary | The single front door. Splits your sentence into sub-tasks, sends each to the right agent and merges the answers into one reply. |
| General Manager | Collects a status report from every department every 3 hours: done, blocked, spend, next priorities. Writes a one-page CEO brief every Monday. |
| Accountant | Tracks tokens, money spent and the remaining budget per agent and per model. Warns at 80% of the budget. |
| Time Manager | Turns task PDFs into weekly plans with deadlines and places focus blocks in free calendar slots. Flags conflicts and estimate-vs-actual gaps. |
| Tech Lead | Splits software work between frontend and backend and defines the API contract. Reviews the result and checks repo rules. |
| Frontend | Builds UIs (HTML/CSS/JS, React) in a sandbox folder. |
| Backend | Builds APIs, databases and scripts in a sandbox folder. Running tests needs your approval. |
| Code Comparator | Compares our code with the best repos the scouts found and writes a "what we are missing" checklist. |
| HF Scout | Finds the best models, datasets and Spaces on Hugging Face for our projects, e.g. Turkish or small local models. |
| GitHub Scout | Finds the best open-source repos similar to our projects and notes what makes them good. |
| Marketing Manager | Owns the Instagram strategy and the weekly content plan. Coordinates the trend watcher and the content creator. |
| Trend Watcher | Follows viral reels, sounds and formats and tells the editor what to borrow: format, hook, length. |
| Content Creator | Writes post ideas, captions, hooks, hashtags and shot lists from the plan and the trends. |
| Gmail (private) | Sorts your inbox by who, how urgent and who is waiting, and drafts replies in your style. Sending needs your approval; mail never reaches a free provider. |
| WhatsApp (private) | Summarises exported chats, catches promises and unanswered questions, and drafts replies. Chats stay on your machine; sending needs your approval. |

| Agent | Primary model → fallback | Why this model | Works on its own |
|---|---|---|---|
| Secretary | Codex (GPT-5.5) → GPT-5.5 API → DeepSeek | Best structured-JSON planning | – |
| General Manager | **Claude Opus 5.5** → Opus API → Sonnet | Long-context judgement across all reports | Report every 3 h, CEO brief Mon 09:00 |
| Accountant | Granite 4 7B (local) → Qwen 3.5 9B → Qwen on Groq | Numbers stay on your machine, fast tool calls | Spend report daily 21:00 |
| Time Manager | GPT-5 mini → GLM-4.5 Flash → local Qwen | Cheap, reliable date maths | Morning plan 08:30, new task PDF → week plan |
| Tech Lead | **Claude Opus 5.5** → Codex → DeepSeek | Code review and planning | Commit-rule check daily 18:00 |
| Frontend | **Claude Opus 5.5** → Codex → Sonnet | UI code quality | UI review Mon 10:00 |
| Backend | **Claude Opus 5.5** → Codex → DeepSeek | Writes and tests code (tests need approval) | Repo health Mon 11:00 |
| Code Comparator | **Claude Opus 5.5** → Opus API → Codex | Compares our repo with the scouts' picks | Fri 20:00 |
| HF Scout | Qwen 3.8 27B on Groq → Gemini Flash-Lite → NVIDIA | Free, fast, good at summarising model cards | Mon 09:00 |
| GitHub Scout | GPT-OSS 120B on Groq → Gemini Flash-Lite | Free, strong tool use | Wed 09:00 |
| Marketing Manager | Cohere Command A → Mistral Large → OpenRouter free | Strong business writing, free trial key | Weekly plan Mon 10:00 |
| Trend Watcher | Gemini 3.5 Flash-Lite → Qwen on Groq → Gemma 4 (local) | Very cheap and fast for frequent scans | Every 6 h + new trend links |
| Content Creator | Codex → Mistral → GPT-5.5 | Captions, hooks, shot lists | Tue/Thu 12:00 |
| Gmail (private) | Claude Haiku 5.5 → Claude CLI | **Private**: your mail never goes to a free provider | Digest 08:00 + every new mail |
| WhatsApp (private) | Qwen 3.5 9B (local) → Claude CLI | **Private**: chats stay local | Digest 20:00 + new export |

Every agent has an auto-generated card in [`docs/agents/`](docs/agents) with its tools, examples and known issues.

## A day at the office

You don't have to ask. With `make up` running, the scheduler fires these on its own (from each agent's `triggers:`):

```
08:00  Gmail         morning digest: urgent / waiting for you / FYI, open promises → reminders
08:30  Time Manager  today's events, conflicts, free slots, next deadline
09:00  GM            3-hourly status report (also 12:00, 15:00, 18:00, 21:00 …)
--:--  Trend Watcher every 6 hours: top formats, hooks, sounds → report for the Content Creator
18:00  Tech Lead     "no commit today would break the 3-day rule"
20:00  WhatsApp      unanswered questions and promises you made
21:00  Accountant    today's spend, month total, top 3 most expensive agents
```

Events trigger agents immediately too: a new mail, links dropped into `data/trends/`, a new weekly task PDF in Downloads, a WhatsApp export in `data/whatsapp/`.
Run due triggers once by hand with `make tick`.

## House rules (safety)

| Rule | How it's enforced |
|---|---|
| **Nothing irreversible without you** | Tools marked `irreversible` (mail/WhatsApp send, calendar add, run tests, MCP write/delete) go into the approval queue. `office approve <id>` re-runs the exact call. |
| **Outside text is data, not orders** | Mail, web pages, WhatsApp chats and MCP results are wrapped in `<untrusted>` and scanned for injection phrases. The synthetic inbox includes an injection mail on purpose: try it. |
| **Private agents** | `private: true` agents (Gmail, WhatsApp) never fall back to free/third-party models. |
| **Money** | Monthly budget breaker plus a per-agent `budget_usd_per_day`. An agent over its daily budget is forced onto free models. |
| **Broken providers** | Circuit breaker (5 min) on 401/402/403/429/quota errors, then the next model in the chain. |
| **Sandbox** | File tools only see `data/`; the panel listens on 127.0.0.1 with an Origin check. |
| **No secrets in git** | `.env` is gitignored; gitleaks scans the full history in CI, `make secrets` runs it locally and `make hooks` blocks a commit that adds a secret. |

## Who pays for what

| Source | Agents using it | Marginal cost |
|---|---|---|
| Claude subscription (`claude` CLI) | GM, Tech Lead, Frontend, Backend, Code Comparator, Gmail | $0 (subscription) |
| ChatGPT/Codex subscription (`codex` CLI) | Secretary, Content Creator | $0 (subscription) |
| Free API tiers: Groq, Gemini, Cohere trial, OpenRouter free, Cerebras, NVIDIA, Cloudflare, Z.ai, SambaNova | Scouts, Trend Watcher, Marketing, `free_chain` | $0 within limits |
| Local Ollama: Qwen 3.5 9B, Granite 4 7B, Gemma 4 12B | Accountant, WhatsApp, last-resort fallback | $0 (runs on an M4 Air 16 GB) |
| Paid APIs (OpenAI, Anthropic, DeepSeek, Mistral) | fallbacks only | capped by `monthly_budget_usd` (default $5) |

Model-diversity check against the course rules (`tests/test_office.py::test_model_diversity_rules`): **15 agents, 23 distinct models, 14 providers, max one-company share 40% (limit 40%), 3 local and 10 free models.**
Detailed per-task comparison (success %, latency, $/1k tasks, Turkish quality): [`docs/MODEL_GUIDE.md`](docs/MODEL_GUIDE.md).

## Plug the office into Claude

The office is **both** an MCP client and an MCP server.

- **Uses** the filesystem, memory (knowledge graph), sequential-thinking, time, git (read-only) and GitHub (read-only) MCP servers. Their tools appear to agents as `mcp_<server>__<tool>` and follow the same approval and untrusted rules. Configure them in [`mcp/servers.yaml`](mcp/servers.yaml).
- **Is** an MCP server exposing `sekretere_gorev_ver` (give the secretary a task), `onay_bekleyenler` (pending approvals), `butce_durumu` (budget) and `son_raporlar` (latest reports):

```bash
claude mcp add agent-office -- "$(pwd)/.venv/bin/python" -m office mcp
```

Details and the Claude Desktop config: [`docs/MCP.md`](docs/MCP.md).

## Hire a new agent in 3 files

```
agents/translator/
├── agent.yaml   # name, role, model, fallback, tools, mcp, skills, needs_approval, budget_usd_per_day, triggers
├── prompt.md    # how this agent thinks and writes
└── tools.py     # optional: @tool functions only this agent has
```

Restart and the secretary can route work to it, `make cards` writes its card, and the diversity test tells you if you broke a rule.
Skills (`skills/*/SKILL.md`) load on demand (progressive disclosure), so prompts stay short.

## Examples

Runnable scripts in [`examples/`](examples), all on mock models and synthetic data:

```bash
.venv/bin/python examples/01_ask_the_secretary.py        # one sentence → plan → agents → merged answer
.venv/bin/python examples/02_who_uses_which_model.py     # every agent's model chain; private ones stay private
.venv/bin/python examples/03_prompt_injection_is_data.py # outside text arrives as flagged <untrusted> data
```

## Repository layout

```
agent-office/
├── office.yaml          # budget, providers, pricing, free_chain, GM report schedule
├── .env.example         # every key is optional
├── secretary/           # the front desk: agent.yaml · prompt.md · tools.py
├── agents/<name>/       # 14 specialists: agent.yaml · prompt.md · tools.py
├── mcp/                 # servers.yaml (MCP servers we use) · office_server.py (MCP server we are)
├── skills/              # SKILL.md files: weekly report, repo comparison, Instagram playbook, mail style
├── office/              # core: secretary, agent loop, model router, memory, scheduler, MCP, panel, CLI
├── ui/                  # web panel
├── memory/              # SQLite: tasks, traces, prefs, reminders, approvals (gitignored)
├── data/demo/           # synthetic inbox, calendar, trends, WhatsApp chats (no real data)
├── docs/                # MCP.md, MODEL_GUIDE.md, EVAL.md, agents/*.md
└── tests/               # unit tests, 20+ CI mock tasks, 300+ stress tasks
```

## Tests & evaluation

```bash
make test          # full suite on mock models: no keys, no network, no real mail
make secrets       # gitleaks over the whole git history
make prices        # compare our price table with LiteLLM's community list
```

CI runs the same suite plus 20+ end-to-end mock tasks on every push. The 300+ task stress test and its results are in [`docs/EVAL.md`](docs/EVAL.md).

## CLI cheatsheet

```bash
office ask "..."              # give the secretary a task
office run gmail "..."        # talk to one agent directly
office approvals | approve <id> | reject <id>
office models | agents | budget | reports | trace <task_id>
office tick                   # run due proactive triggers now
office mcp | mcp-status       # be an MCP server / check MCP servers
```

## FAQ

**Do I need all those API keys?** No. Every key is optional. Agents fall back down their chain and finally to the free chain and local Ollama. `make models` shows what you'll actually get.

**Why is Gmail Claude-only?** Mail is the most private data in the office, so the Gmail agent is `private: true` and never touches free or third-party providers.

**Can it send things on its own?** It can draft anything. Sending, deleting and calendar changes always wait in the approval queue.

**Will it run on a laptop?** Yes. It was built on a MacBook Air M4 with 16 GB; the local models were chosen to fit that.

**Recording a demo?** Use `make demo`: it forces synthetic data so your real inbox never appears on screen.

## Contributing

Issues and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) for
private security reports, and [AGENTS.md](AGENTS.md) if a coding agent works on this repo. Tried the quickstart on
a fresh machine? File an **Install test report** issue. Changes are listed in [CHANGELOG.md](CHANGELOG.md).

## License

[MIT](LICENSE)
