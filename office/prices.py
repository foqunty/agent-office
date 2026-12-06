"""Compare office.yaml prices with LiteLLM's community price list (github.com/BerriAI/litellm).

Run: make prices. Read-only: it prints differences, it never edits office.yaml.
"""
from __future__ import annotations

import json
import urllib.request

LITELLM = "https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json"


def compare(cfg, table: dict | None = None) -> list[tuple[str, float, float, float | None, float | None]]:
    table = table if table is not None else json.load(urllib.request.urlopen(LITELLM, timeout=30))
    rows = []
    for ref, price in cfg.pricing.items():
        if "*" in ref or price.get("free"):
            continue
        model = ref.split("/", 1)[1]
        hit = table.get(model) or table.get(ref) or table.get(model.split("/")[-1])
        lin = hit and hit.get("input_cost_per_token")
        lout = hit and hit.get("output_cost_per_token")
        rows.append((ref, price["in"], price["out"], lin and round(lin * 1e6, 3), lout and round(lout * 1e6, 3)))
    return rows


def main() -> int:
    from .config import load_config
    print(f"{'model':<34} {'ours in/out $/1M':>18}   litellm in/out")
    for ref, i, o, li, lo in compare(load_config()):
        mark = "" if li is None else ("  ok" if (abs(li - i) < 0.01 and abs(lo - o) < 0.01) else "  DIFFERS")
        theirs = "not listed" if li is None else f"{li}/{lo}"
        print(f"{ref:<34} {f'{i}/{o}':>18}   {theirs}{mark}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
