# Agent Office — one command to run everything locally
PY ?= python3
VENV := .venv
BIN := $(VENV)/bin

.PHONY: up demo setup env test ci doctor models cards mcp mcp-status tick clean mcp-extras secrets hooks prices

up: setup env ## install (once) and start panel + scheduler on http://localhost:8765
	$(BIN)/python -m office serve

setup: $(BIN)/python
$(BIN)/python:
	@$(PY) -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null || { echo "Agent Office needs Python 3.11 or newer (found: $$($(PY) --version 2>&1)). See README, Quickstart step 1 (e.g. make demo PY=python3.11)."; exit 1; }
	@$(PY) -c 'import ensurepip, venv' 2>/dev/null || { echo "Python's venv module is missing. Ubuntu, Debian or WSL: sudo apt install python3-venv"; exit 1; }
	$(PY) -m venv $(VENV)
	$(BIN)/pip install -q -e ".[dev]"

env:
	@test -f .env || (cp .env.example .env && echo "Created .env from .env.example — add the keys you have (all optional).")

test: setup ## full test suite with mock models (no keys, no network)
	OFFICE_MOCK=1 OFFICE_NO_DOTENV=1 OFFICE_DB=:memory: $(BIN)/python -m pytest -q

ci: test

doctor: setup ## check Python, port, CLIs, Ollama and keys; says how to fix what is missing
	$(BIN)/python -m office doctor

models: setup ## show which model each agent will really use with your keys
	$(BIN)/python -m office models

cards: setup ## regenerate docs/agents/*.md from agent.yaml
	$(BIN)/python -m office cards

mcp: setup ## run the office as an MCP server (stdio)
	$(BIN)/python -m office mcp

tick: setup ## run due proactive triggers once
	$(BIN)/python -m office tick

clean:
	rm -rf $(VENV) memory/*.db data/out

mcp-status: setup ## connect to every MCP server and list tools
	$(BIN)/python -m office mcp-status

demo: setup ## panel with mock models, synthetic data, its own database and output folder (no keys, .env ignored)
	OFFICE_DEMO=1 OFFICE_MOCK=1 OFFICE_NO_DOTENV=1 OFFICE_DB=memory/demo.db OFFICE_OUT=data/demo-out $(BIN)/python -m office serve

mcp-extras: setup ## install the official Python MCP servers (time, git)
	$(BIN)/pip install -q -e ".[mcp-extras]"

secrets: ## scan the whole git history for secrets with gitleaks (brew install gitleaks)
	gitleaks git . --redact --verbose

hooks: ## block commits that add a secret (local gitleaks pre-commit hook)
	cp scripts/pre-commit .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit

prices: setup ## compare our price table with LiteLLM's community price list
	$(BIN)/python -m office.prices
