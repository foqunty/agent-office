"""Fill the measured tables in docs/MODEL_GUIDE.md from docs/bench/results*.csv.

    .venv/bin/python scripts/make_model_guide.py

Only the regions between <!-- auto:NAME --> and <!-- /auto:NAME --> are rewritten; the prose stays as written.
"""
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from office.bench import OUT, all_rows, summary  # noqa: E402

GUIDE = Path(__file__).resolve().parent.parent / "docs" / "MODEL_GUIDE.md"
TYPES = ["mail_summary", "prioritization", "routing", "numeric", "calendar", "reminder", "long_doc",
         "turkish_writing", "tool_call"]
NAMES = {"mail_summary": "Mail reading and summary", "prioritization": "Mail prioritisation", "routing": "Routing",
         "numeric": "Numeric analysis", "calendar": "Calendar and study planning", "reminder": "Reminder extraction",
         "long_doc": "Long document reading", "turkish_writing": "Turkish writing", "tool_call": "Tool-call accuracy"}


def cost(model, s):
    if model.startswith("ollama/"):
        return "0 (local)"
    if model.startswith(("claude_cli/", "codex/")):
        return f"{s['usd_per_1k']:.2f} (API list price; $0 on subscription)"
    return f"{s['usd_per_1k']:.2f}" + (" (free tier)" if s["free"] else "")


def per_type(S, full):
    out = []
    for t in TYPES:
        out += [f"\n### {NAMES[t]}\n", "| Model | Success | Avg latency | $/1k tasks | TR (1-5) |", "|---|---|---|---|---|"]
        rows = [(m, s) for (tt, m), s in S.items() if tt == t and m in full]
        for m, s in sorted(rows, key=lambda x: (-x[1]["success"], x[1]["latency"] or 999)):
            out.append(f"| `{m}` | {s['success']}% ({s['n']}) | {s['latency']} s | {cost(m, s)} | {s['tr'] or '–'} |")
    return "\n".join(out)


def overall(S, models, min_n):
    agg = defaultdict(lambda: {"n": 0, "ok": 0, "lat": [], "tr": []})
    for (t, m), s in S.items():
        if m in models:
            a = agg[m]
            a["n"] += s["n"]
            a["ok"] += round(s["success"] * s["n"] / 100)
            if s["latency"] is not None:
                a["lat"].append(s["latency"])
            if s["tr"]:
                a["tr"].append(s["tr"])
    out = ["| Model | Tasks | Success | Avg latency | TR (1-5) |", "|---|---|---|---|---|"]
    for m, a in sorted(agg.items(), key=lambda kv: -(kv[1]["ok"] / max(1, kv[1]["n"]))):
        if a["n"] < min_n:
            continue
        lat = round(sum(a["lat"]) / len(a["lat"]), 1) if a["lat"] else "–"
        tr = round(sum(a["tr"]) / len(a["tr"]), 1) if a["tr"] else "–"
        out.append(f"| `{m}` | {a['n']} | {round(100 * a['ok'] / a['n'])}% | {lat} s | {tr} |")
    return "\n".join(out)


def main():
    rows = all_rows()
    S = summary(rows)
    count = defaultdict(int)
    for (t, m), s in S.items():
        count[m] += s["n"]
    full = {m for m, n in count.items() if n >= 30}
    screen = {m for m, n in count.items() if n < 30}
    sweep = list(csv.DictReader((OUT.parent / "sweep.csv").open(encoding="utf-8")))
    parts = {
        "full": overall(S, full, 30),
        "types": per_type(S, full),
        "screen": overall(S, screen, 5),
        "sweep": f"{sum(r['ok'] == '1' for r in sweep)} of {len(sweep)} listed chat models answered a Turkish test prompt; "
                 f"failures were paid-only, retired or non-chat models. Raw list: [`docs/bench/sweep.csv`](bench/sweep.csv).",
    }
    with (OUT.parent / "results_all.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(rows[0].keys()))
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["model"], r["id"])))
    text = GUIDE.read_text(encoding="utf-8")
    for name, body in parts.items():
        text = re.sub(rf"<!-- auto:{name} -->.*?<!-- /auto:{name} -->",
                      f"<!-- auto:{name} -->\n{body}\n<!-- /auto:{name} -->", text, flags=re.S)
    GUIDE.write_text(text, encoding="utf-8")
    print(f"full: {len(full)} models, screen: {len(screen)} models -> {GUIDE}")


if __name__ == "__main__":
    main()
