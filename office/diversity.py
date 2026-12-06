"""Checks the NEXA model-diversity rules on the configured (primary) models."""
from __future__ import annotations

import collections

from .llm import expand

# provider → model company (for the "max 40% from one company" rule)
COMPANY = {"openai": "openai", "codex": "openai", "anthropic": "anthropic", "claude_cli": "anthropic",
           "gemini": "google", "antigravity": "google", "deepseek": "deepseek", "mistral": "mistral",
           "cohere": "cohere", "ollama": "local", "openrouter": "openrouter", "zai": "zhipu"}


def company_of(ref: str) -> str:
    provider, _, model = expand(ref).partition("/")
    if provider == "groq":  # groq hosts other companies' open models
        return "alibaba (qwen)" if "qwen" in model else ("openai" if "gpt-oss" in model else "groq")
    return COMPANY.get(provider, provider)


def report(cfg) -> dict:
    agents = [a for a in cfg.agents.values() if a.enabled]
    primaries = [expand(a.model) for a in agents]
    all_models = {expand(m) for a in agents for m in a.chain} | {expand(m) for m in cfg.free_chain}
    family = {"codex": "openai", "claude_cli": "anthropic", "antigravity": "gemini"}
    providers = {family.get(m.split("/")[0], m.split("/")[0]) for m in all_models}
    companies = collections.Counter(company_of(m) for m in primaries)
    free = {m for m in all_models if (cfg.pricing.get(m) or cfg.pricing.get(m.split("/")[0] + "/*") or {}).get("free")
            and m.split("/")[0] in {"gemini", "groq", "openrouter", "cohere", "cerebras", "nvidia", "cloudflare", "zai", "sambanova"}}
    local = {m for m in all_models if m.startswith("ollama/")}
    top_share = max(companies.values()) / len(primaries)
    return {
        "agents": len(agents), "distinct_models": len(all_models), "providers": sorted(providers),
        "companies_primary": dict(companies), "max_company_share": round(top_share, 3),
        "free_models": sorted(free), "local_models": sorted(local),
        "ok": len(all_models) >= 10 and len(providers) >= 6 and top_share <= 0.40 and len(free) >= 2 and len(local) >= 1,
    }
