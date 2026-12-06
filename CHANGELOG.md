# Changelog

## Unreleased
- Official time and git MCP servers (git is read-only, pinned to this repo, option-like arguments refused).
- MCP tool annotations on the office's own MCP server.
- gitleaks config, local pre-commit hook, `make secrets`; LiteLLM price check (`make prices`).
- Runnable `examples/`, Docker demo image, issue and PR templates, security and contributing guides.
- Instagram Editor & Publisher removed for now (drafts and trends stay).
- NVIDIA free model switched to nemotron-3-ultra after gpt-oss-120b was retired there.
- Model benchmark (`python -m office.bench`, 54 tasks, 9 types) and `docs/MODEL_GUIDE.md` with measured results.
- Google AI subscription through the Antigravity CLI (`agy`, `USE_ANTIGRAVITY_CLI`); Trend Watcher now uses Gemini 4 Neon.
- Providers without a working key or plan removed (OpenAI API, Anthropic API, DeepSeek, Mistral, Cerebras, Z.ai, SambaNova).
- Local models that answer in a reasoning field (fitkoc) are now read correctly.

## 0.1.0 (2026-12-05)
- Secretary + specialists, provider-agnostic model router with fallbacks and budget guard.
- Approval queue, untrusted-content wrapping, taint and privacy propagation.
- MCP client (filesystem, memory, sequential-thinking, GitHub) and the office as an MCP server.
- Local panel, scheduler, auto-generated agent cards, mock CI suite.
