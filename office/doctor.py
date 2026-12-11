"""`office doctor`: what works on this machine and how to fix what does not. Reads names only, never key values."""
from __future__ import annotations

import os
import shutil
import socket
import sys
import urllib.request

from .config import ROOT

CLIS = [("claude", "USE_CLAUDE_CLI", "Claude subscription"), ("codex", "USE_CODEX_CLI", "ChatGPT subscription"),
        ("agy", "USE_ANTIGRAVITY_CLI", "Google AI subscription")]
KEYS = ["GROQ_API_KEY", "GEMINI_API_KEY", "NVIDIA_API_KEY", "COHERE_API_KEY", "OPENROUTER_API_KEY"]


def checks() -> list[tuple[bool, str, str]]:
    """(ok, what, how to fix)."""
    out = [(sys.version_info >= (3, 11), f"Python {sys.version.split()[0]}", "install Python 3.11 or newer")]
    with socket.socket() as s:
        free = s.connect_ex(("127.0.0.1", 8765)) != 0
    out.append((free, "port 8765 free" if free else "port 8765 in use",
                "the office may already run (open http://localhost:8765), or stop the other program"))
    out.append(((ROOT / ".env").exists(), ".env file", "cp .env.example .env, then fill in what you have"))
    for cmd, flag, what in CLIS:
        on, found = os.environ.get(flag) == "1", shutil.which(cmd) is not None
        if on or found:
            out.append((on and found, f"{cmd} CLI ({what})",
                        f"install and sign in to `{cmd}`" if on else f"set {flag}=1 in .env to use it"))
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    try:
        urllib.request.urlopen(host + "/api/tags", timeout=2).close()
        ollama = True
    except Exception:  # noqa: BLE001 - any failure means not reachable
        ollama = False
    out.append((ollama, "Ollama reachable", "install Ollama and run `ollama serve`, then `ollama pull qwen3.5:9b`; "
                                            "local agents fall back until then"))
    keys = [k for k in KEYS if os.environ.get(k)]
    out.append((bool(keys), f"free API keys set: {', '.join(keys) or 'none'}", "add a free key such as GROQ_API_KEY"))
    out.append((shutil.which("npx") is not None, "Node.js (npx) for MCP servers", "optional: install Node.js"))
    return out


def run(office) -> int:
    bad = 0
    for ok, what, fix in checks():
        print(f"{'[ok]' if ok else '[fix]':<6} {what}" + ("" if ok else f"  ->  {fix}"))
        bad += not ok
    rows = office.model_status()
    off = [r for r in rows if not r["active"]]
    moved = [r for r in rows if r["active"] and r["active"] != r["primary"]]
    for r in moved:
        print(f"[note] {r['agent']}: {r['primary']} is not available, uses {r['active']}")
    for r in off:
        print(f"[fix]  {r['agent']}: no model available  ->  see the table in README, Quickstart")
    print(f"{len(rows) - len(off)} of {len(rows)} agents can run. Full list: office models")
    return 1 if off else 0
