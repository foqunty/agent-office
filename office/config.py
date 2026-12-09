"""Loads office.yaml, agents/<name>/agent.yaml and .env (no secrets ever logged)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = Path(os.environ.get("OFFICE_OUT") or ROOT / "data" / "out")  # demo runs write elsewhere


def load_env(path: Path | None = None) -> None:
    """Minimal .env loader: KEY=VALUE lines, existing env vars win."""
    path = path or ROOT / ".env"
    if os.environ.get("OFFICE_NO_DOTENV") == "1" or not path.exists():  # tests never read real keys
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if value and key not in os.environ:
            os.environ[key] = value


@dataclass
class AgentSpec:
    name: str
    title: str
    department: str
    role: str
    model: str
    fallback: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    mcp: list[str] = field(default_factory=list)
    needs_approval: list[str] = field(default_factory=list)
    triggers: list[str] = field(default_factory=list)
    reports_to: str = "secretary"
    budget_usd_per_day: float = 0.5
    keywords: list[str] = field(default_factory=list)
    model_reason: str = ""
    examples: list[dict] = field(default_factory=list)
    known_issues: list[str] = field(default_factory=list)
    enabled: bool = True
    private: bool = False  # True → never use the free chain
    colleagues: list[str] = field(default_factory=list)
    prompt: str = ""
    path: Path | None = None

    @property
    def chain(self) -> list[str]:
        return [self.model, *self.fallback]


@dataclass
class OfficeConfig:
    name: str
    monthly_budget_usd: float
    free_chain: list[str]
    pricing: dict[str, dict]
    providers: dict[str, dict]
    agents: dict[str, AgentSpec]
    disabled: list[str]
    raw: dict


def _load_agent(folder: Path) -> AgentSpec:
    data = yaml.safe_load((folder / "agent.yaml").read_text(encoding="utf-8")) or {}
    prompt_file = folder / "prompt.md"
    data["prompt"] = prompt_file.read_text(encoding="utf-8") if prompt_file.exists() else ""
    data.setdefault("name", folder.name)
    known = set(AgentSpec.__dataclass_fields__)
    spec = AgentSpec(**{k: v for k, v in data.items() if k in known})
    spec.path = folder
    return spec


def load_config(root: Path | None = None) -> OfficeConfig:
    root = root or ROOT
    load_env(root / ".env")
    raw = yaml.safe_load((root / "office.yaml").read_text(encoding="utf-8")) or {}
    servers_file = root / "mcp" / "servers.yaml"
    if servers_file.exists():
        raw["mcp_servers"] = (yaml.safe_load(servers_file.read_text(encoding="utf-8")) or {}).get("servers", {})
    disabled = raw.get("disabled_agents", []) or []
    agents: dict[str, AgentSpec] = {}
    folders = [root / "secretary"] + sorted((root / "agents").iterdir())  # secretary/ = routing + planning + merging
    for folder in folders:
        if (folder / "agent.yaml").exists():
            spec = _load_agent(folder)
            spec.enabled = spec.enabled and spec.name not in disabled
            agents[spec.name] = spec
    budget = float(os.environ.get("OFFICE_MONTHLY_BUDGET_USD") or raw.get("monthly_budget_usd", 5))
    return OfficeConfig(
        name=raw.get("name", "Agent Office"),
        monthly_budget_usd=budget,
        free_chain=raw.get("free_chain", []),
        pricing=raw.get("pricing", {}),
        providers=raw.get("providers", {}),
        agents=agents,
        disabled=disabled,
        raw=raw,
    )
