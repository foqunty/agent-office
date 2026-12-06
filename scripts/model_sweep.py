"""List every chat model each configured key can reach and test it once (Turkish one-liner).

    .venv/bin/python scripts/model_sweep.py   ->  docs/bench/sweep.csv
"""
import csv
import json
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from office.config import ROOT, load_config, load_env  # noqa: E402
from office.llm import ModelRouter, expand  # noqa: E402

load_env()
cfg = load_config()
router = ModelRouter(cfg, mock=False)
SKIP = re.compile(r"embed|rerank|guard|safety|whisper|tts|audio|image|vision-only|imagen|veo|lyria|moderation|"
                  r"aqa|learnlm|clip|ocr|bge|distil|resnet|detr|stable-diffusion|flux|melotts|nova-3|aura|"
                  r"orpheus|playai|smart-turn|transcribe|translate|deepgram|segment|depth|retriever|reward|parse", re.I)


def get(url, headers):
    headers = {"User-Agent": "agent-office-sweep/1.0", **headers}
    try:
        return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60))
    except Exception as exc:  # noqa: BLE001 - one provider's list failing must not stop the sweep
        print("model list failed:", url.split("?")[0], exc, flush=True)
        return {"data": [], "models": [], "result": []}


def models():
    out = []
    k = os.environ
    if k.get("GROQ_API_KEY"):
        out += ["groq/" + m["id"] for m in get("https://api.groq.com/openai/v1/models",
                                               {"Authorization": "Bearer " + k["GROQ_API_KEY"]})["data"]]
    if k.get("GEMINI_API_KEY"):
        data = get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200&key=" + k["GEMINI_API_KEY"], {})
        out += ["gemini/" + m["name"].split("/", 1)[1] for m in data["models"]
                if "generateContent" in m.get("supportedGenerationMethods", [])]
    if k.get("COHERE_API_KEY"):
        data = get("https://api.cohere.com/v1/models?endpoint=chat&page_size=100",
                   {"Authorization": "Bearer " + k["COHERE_API_KEY"]})
        out += ["cohere/" + m["name"] for m in data["models"]]
    if k.get("NVIDIA_API_KEY"):
        out += ["nvidia/" + m["id"] for m in get("https://integrate.api.nvidia.com/v1/models",
                                                 {"Authorization": "Bearer " + k["NVIDIA_API_KEY"]})["data"]]
    if k.get("CLOUDFLARE_API_TOKEN") and k.get("CLOUDFLARE_ACCOUNT_ID"):
        url = (f"https://api.cloudflare.com/client/v4/accounts/{k['CLOUDFLARE_ACCOUNT_ID']}/ai/models/search"
               "?task=Text%20Generation&per_page=200")
        out += ["cloudflare/" + m["name"] for m in get(url, {"Authorization": "Bearer " + k["CLOUDFLARE_API_TOKEN"]})["result"]]
    if k.get("OPENROUTER_API_KEY"):
        data = get("https://openrouter.ai/api/v1/models", {})["data"]
        out += ["openrouter/" + m["id"] for m in data if m["id"].endswith(":free")] + ["openrouter/openrouter/free"]
    tags = json.load(urllib.request.urlopen(expand("${OLLAMA_HOST}") + "/api/tags", timeout=10))["models"]
    out += ["ollama/" + m["name"] for m in tags]
    out += ["claude_cli/haiku", "claude_cli/sonnet", "claude_cli/opus", "codex/default", "antigravity/gemini-4-neon-low"]
    return [m for m in dict.fromkeys(out) if not SKIP.search(m)]


def probe(ref):
    p, m = router.split(ref)
    spec = cfg.providers[p]
    msgs = [{"role": "user", "content": "Türkçe tek cümleyle cevap ver: Yapay zeka ajanı nedir?"}]
    t0 = time.time()
    for attempt in range(3):
        try:
            res = (router._cli(p, spec, m, msgs, None, None, False, 180) if spec["kind"] == "cli"
                   else router._http(p, spec, m, msgs, None, False, 120))
            return {"model": ref, "ok": 1, "latency": round(time.time() - t0, 2),
                    "answer": re.sub(r"<think>.*?</think>", "", res.text or "", flags=re.S).strip()[:160], "error": ""}
        except Exception as exc:  # noqa: BLE001
            err = str(exc)[:200]
            if "429" in err and attempt < 2:
                time.sleep(20)
                continue
            return {"model": ref, "ok": 0, "latency": "", "answer": "", "error": err}


refs = models()
print(len(refs), "candidate chat models", flush=True)
local = [r for r in refs if r.startswith("ollama/")]
remote = [r for r in refs if not r.startswith("ollama/")]
with ThreadPoolExecutor(8) as pool:
    rows = list(pool.map(probe, remote))
rows += [probe(r) for r in local]
out = ROOT / "docs" / "bench" / "sweep.csv"
with out.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, ["model", "ok", "latency", "answer", "error"])
    w.writeheader()
    w.writerows(rows)
print(sum(r["ok"] for r in rows), "of", len(rows), "answered ->", out)
