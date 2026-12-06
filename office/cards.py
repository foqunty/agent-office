"""Generate docs/agents/<name>.md agent cards from agents/<name>/agent.yaml (single source of truth)."""
from __future__ import annotations

from .config import ROOT, load_config


def card(a, office_cfg) -> str:
    def lst(items):
        return "\n".join(f"- `{i}`" for i in items) or "- none"
    trig = "\n".join(f"- {t.get('cron') or t.get('event')}: {t.get('task', '')}" if isinstance(t, dict) else f"- {t}"
                     for t in a.triggers) or "- none (works on request)"
    examples = "\n".join(f"| {e['in']} | {e['out']} |" for e in a.examples)
    issues = "\n".join(f"- {i}" for i in a.known_issues) or "- none known yet"
    return f"""# {a.title} (`{a.name}`)

**Department:** {a.department} · **Reports to:** {a.reports_to}

## What it does
{a.role}

## Model
- Primary: `{a.model}` — {a.model_reason}
- Fallback: {', '.join(f'`{m}`' for m in a.fallback) or 'none'} {'→ private agent: no free or third-party fallback, it stops instead' if a.private else '→ then the office free chain: ' + ', '.join(f'`{m}`' for m in office_cfg.free_chain)}

## Tools
{lst(a.tools)}

## Permissions
- Needs human approval: {', '.join(f'`{t}`' for t in a.needs_approval) or 'irreversible tools only (automatic)'}
- Skills: {', '.join(f'`{s}`' for s in a.skills) or 'none'} · MCP servers: {', '.join(f'`{m}`' for m in a.mcp) or 'none (built-in tools)'}

## Proactive behaviour
{trig}

## Example tasks
| Input | Output |
|---|---|
{examples}

## Known issues
{issues}
"""


def write_cards() -> list[str]:
    cfg = load_config()
    out_dir = ROOT / "docs" / "agents"
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for a in cfg.agents.values():
        path = out_dir / f"{a.name}.md"
        path.write_text(card(a, cfg), encoding="utf-8")
        written.append(str(path.relative_to(ROOT)))
    return written
