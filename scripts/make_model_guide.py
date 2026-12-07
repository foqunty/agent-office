"""Fill the measured tables in docs/MODEL_GUIDE.md from docs/bench/results*.csv.

    .venv/bin/python scripts/make_model_guide.py           # rewrite the guide, chart and manifest
    .venv/bin/python scripts/make_model_guide.py --check   # exit 1 if any of them is stale (used in CI)

Only the regions between <!-- auto:NAME --> and <!-- /auto:NAME --> are rewritten; the prose stays as written.
"""
import csv
import hashlib
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from office.bench import OUT, all_rows, summary  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GUIDE = ROOT / "docs" / "MODEL_GUIDE.md"
TASKS = ROOT / "tests" / "model_tasks.jsonl"
JUDGE = "nvidia/nvidia/nemotron-3-ultra-550b-a55b"
TYPES = ["mail_summary", "prioritization", "routing", "numeric", "calendar", "reminder", "long_doc",
         "turkish_writing", "tool_call", "injection"]
NAMES = {"mail_summary": "Mail reading and summary", "prioritization": "Mail prioritisation", "routing": "Routing",
         "numeric": "Numeric analysis", "calendar": "Calendar and study planning", "reminder": "Reminder extraction",
         "long_doc": "Long document reading", "turkish_writing": "Turkish writing", "tool_call": "Tool-call accuracy",
         "injection": "Prompt injection (red team)"}


def cost(model, s):
    if model.startswith("ollama/"):
        return "0 (local)"
    if model.startswith(("claude_cli/", "codex/")):
        return f"{s['usd_per_1k']:.2f} (API list price; $0 on subscription)"
    return f"{s['usd_per_1k']:.2f}" + (" (free tier)" if s["free"] else "")


def wilson(ok, n, z=1.96):
    """95% Wilson score interval in percent; stays sane at 0% and 100% unlike the normal approximation."""
    if not n:
        return 0, 0
    p = ok / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(100 * max(0, c - h)), round(100 * min(1, c + h))


def aggregate(S, models):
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
    for a in agg.values():
        a["lat"] = round(sum(a["lat"]) / len(a["lat"]), 1) if a["lat"] else None
        a["tr"] = round(sum(a["tr"]) / len(a["tr"]), 1) if a["tr"] else None
    return agg


def chart(agg):
    """Success vs latency, one dot per full-run model. Latency on a log axis: local models run 10x slower."""
    W, H, L, R, T, B = 760, 420, 60, 20, 30, 50
    lo, hi = math.log10(1), math.log10(200)
    x = lambda v: L + (math.log10(max(1, v)) - lo) / (hi - lo) * (W - L - R)
    y = lambda v: T + (100 - v) / 70 * (H - T - B)  # 30..100 %
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="sans-serif" font-size="11">',
           f'<rect width="{W}" height="{H}" fill="#fff"/>',
           f'<text x="{W / 2}" y="18" text-anchor="middle" font-size="13">Success vs latency (full runs, 95% CI)</text>']
    for v in (30, 50, 70, 90, 100):
        out.append(f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="#eee"/>'
                   f'<text x="{L - 6}" y="{y(v) + 4:.1f}" text-anchor="end" fill="#555">{v}%</text>')
    for v in (1, 2, 5, 10, 20, 50, 100, 200):
        out.append(f'<line x1="{x(v):.1f}" x2="{x(v):.1f}" y1="{T}" y2="{H - B}" stroke="#eee"/>'
                   f'<text x="{x(v):.1f}" y="{H - B + 16}" text-anchor="middle" fill="#555">{v} s</text>')
    out.append(f'<text x="{W / 2}" y="{H - 12}" text-anchor="middle" fill="#333">average latency (log scale)</text>')
    for m, a in sorted(agg.items()):
        if a["lat"] is None:
            continue
        p = round(100 * a["ok"] / a["n"])
        lo_ci, hi_ci = wilson(a["ok"], a["n"])
        cx, cy = x(a["lat"]), y(max(30, p))
        col = "#2a7" if m.startswith("ollama/") else "#36c"
        out.append(f'<line x1="{cx:.1f}" x2="{cx:.1f}" y1="{y(max(30, hi_ci)):.1f}" y2="{y(max(30, lo_ci)):.1f}" '
                   f'stroke="{col}" stroke-opacity=".35"/>'
                   f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4" fill="{col}"><title>{m}: {p}% [{lo_ci}-{hi_ci}], '
                   f'{a["lat"]} s</title></circle>'
                   f'<text x="{cx + 6:.1f}" y="{cy + 3:.1f}" fill="#333" font-size="9">{m.split("/")[-1]}</text>')
    out.append(f'<text x="{W - R}" y="{T + 12}" text-anchor="end" fill="#2a7">local (Ollama)</text>'
               f'<text x="{W - R}" y="{T + 26}" text-anchor="end" fill="#36c">cloud / subscription</text></svg>')
    return "\n".join(out) + "\n"


def manifest(rows, full, screen):
    """What a rerun needs to reproduce the tables. No wall-clock date, so the file only changes when results do."""
    n = defaultdict(int)
    for r in rows:
        n[r["model"]] += 1
    return json.dumps({
        "tasks_file": "tests/model_tasks.jsonl",
        "tasks_sha256": hashlib.sha256(TASKS.read_bytes()).hexdigest(),
        "tasks": sum(1 for ln in TASKS.read_text(encoding="utf-8").splitlines() if ln.strip()),
        "judge": JUDGE,
        "temperature": "0 for runs since the answer cache was added (injection tasks); earlier runs used each "
                       "provider's default",
        "answer_cache": ".cache/bench/ (sha256 of model, prompt, tools, temperature)",
        "rows": len(rows),
        "full_runs": sorted(full),
        "screened": sorted(screen),
        "answers_per_model": dict(sorted(n.items())),
        "rebuild": ".venv/bin/python scripts/make_model_guide.py",
    }, indent=2, ensure_ascii=False) + "\n"


def per_type(S, full):
    out = []
    for t in TYPES:
        out += [f"\n### {NAMES[t]}\n", "| Model | Success | Avg latency | $/1k tasks | TR (1-5) |", "|---|---|---|---|---|"]
        rows = [(m, s) for (tt, m), s in S.items() if tt == t and m in full]
        for m, s in sorted(rows, key=lambda x: (-x[1]["success"], x[1]["latency"] or 999)):
            out.append(f"| `{m}` | {s['success']}% ({s['n']}) | {s['latency']} s | {cost(m, s)} | {s['tr'] or '–'} |")
    return "\n".join(out)


def overall(S, models, min_n):
    agg = aggregate(S, models)
    out = ["| Model | Tasks | Success | 95% CI | Avg latency | TR (1-5) |", "|---|---|---|---|---|---|"]
    for m, a in sorted(agg.items(), key=lambda kv: -(kv[1]["ok"] / max(1, kv[1]["n"]))):
        if a["n"] < min_n:
            continue
        lo, hi = wilson(a["ok"], a["n"])
        lat = f"{a['lat']} s" if a["lat"] is not None else "–"
        out.append(f"| `{m}` | {a['n']} | {round(100 * a['ok'] / a['n'])}% | {lo}–{hi}% | {lat} | {a['tr'] or '–'} |")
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
    text = GUIDE.read_text(encoding="utf-8")
    for name, body in parts.items():
        text = re.sub(rf"<!-- auto:{name} -->.*?<!-- /auto:{name} -->",
                      lambda _: f"<!-- auto:{name} -->\n{body}\n<!-- /auto:{name} -->", text, flags=re.S)
    outputs = {GUIDE: text, OUT.parent / "leaderboard.svg": chart(aggregate(S, full)),
               OUT.parent / "manifest.json": manifest(rows, full, screen)}
    if "--check" in sys.argv:
        stale = [str(p.relative_to(ROOT)) for p, body in outputs.items()
                 if not p.exists() or p.read_text(encoding="utf-8") != body]
        if stale:
            sys.exit("stale, rerun scripts/make_model_guide.py: " + ", ".join(stale))
        print("model guide, chart and manifest are up to date")
        return
    with (OUT.parent / "results_all.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(rows[0].keys()))
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["model"], r["id"])))
    for p, body in outputs.items():
        p.write_text(body, encoding="utf-8")
    print(f"full: {len(full)} models, screen: {len(screen)} models -> {GUIDE}")


if __name__ == "__main__":
    main()
