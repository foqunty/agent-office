"""Subscription model policy (office.yaml `model_policy`): which model class and effort one call may use.

routine and routing work runs on the light class at low effort, specialist work on the mid class at medium,
and the strongest class only when the user picked it for the task, at medium effort at most and within a
local call limit. A fallback stays on the same provider class or goes lighter; it never climbs to the strong
class, and a quota error never moves a call to a paid API.
"""
from __future__ import annotations

import datetime as dt
import fnmatch
import json

RANK = {"light": 0, "mid": 1, "strong": 2}
EFFORTS = ["none", "minimal", "low", "medium", "high", "xhigh", "max", "ultra"]


class ModelPolicy:
    def __init__(self, conf: dict, memory=None, is_free=None):
        self.c, self.mem, self.is_free = conf, memory, is_free or (lambda ref: True)

    # ---- classes -----------------------------------------------------------------
    def tier(self, ref: str) -> str | None:
        provider, _, model = ref.partition("/")
        for name, patterns in (self.c.get("tiers", {}).get(provider) or {}).items():
            if any(fnmatch.fnmatch(model, p) for p in patterns):
                return name
        return None

    def pick(self, provider: str, tier: str) -> str | None:
        models = (self.c.get("tiers", {}).get(provider) or {}).get(tier) or []
        first = next((m for m in models if "*" not in m), None)
        return f"{provider}/{first}" if first else None

    def effort(self, ref: str, tier: str) -> str | None:
        provider, _, model = ref.partition("/")
        if any(fnmatch.fnmatch(model, p) for p in (self.c.get("no_effort") or {}).get(provider, [])):
            return None
        want = self.c.get("effort", {}).get(tier)
        cap = self.c.get("strong_max_effort", "medium") if tier == "strong" else None
        if want and cap and EFFORTS.index(want) > EFFORTS.index(cap):
            want = cap
        ok = self.c.get("efforts", {}).get(provider)
        return want if want and ok and want in ok else None

    # ---- the local limit for the strongest class -----------------------------------------
    def strong_used(self, task_id: int | None) -> tuple[int, int]:
        if not self.mem:
            return 0, 0
        midnight = dt.datetime.combine(dt.date.today(), dt.time()).timestamp()
        rows = self.mem._all("SELECT task_id, ts FROM steps WHERE kind='model' AND detail LIKE '%\"tier\": \"strong\"%'")
        return sum(1 for r in rows if task_id and r["task_id"] == task_id), sum(1 for r in rows if r["ts"] >= midnight)

    def strong_left(self, task_id: int | None) -> tuple[bool, str]:
        lim = self.c.get("strong_limit", {})
        per_task, per_day = int(lim.get("per_task", 1)), int(lim.get("per_day", 3))
        used_task, used_day = self.strong_used(task_id)
        if used_task >= per_task:
            return False, f"strong model limit for this task reached ({used_task}/{per_task}, local count)"
        if used_day >= per_day:
            return False, f"daily strong model limit reached ({used_day}/{per_day}, local count)"
        return True, ""

    # ---- one call ---------------------------------------------------------------------------
    def plan(self, refs: list[str], purpose: str, strong: bool = False, task_id: int | None = None,
             skip_local: bool = False) -> tuple[list[tuple[str, str | None, str]], list[str]]:
        """refs in order -> [(ref, effort, tier)], notes on every change made."""
        notes: list[str] = []
        want = self.c.get("purpose_tier", {}).get(purpose, "mid")
        if strong:
            ok, why = self.strong_left(task_id)
            want = "strong" if ok else want
            if not ok:
                notes.append(f"{why} → {want} class")
        from .llm import expand
        local = expand(self.c["local_model"]) if self.c.get("local_model") else None
        if local and purpose in (self.c.get("local_first") or []) and not skip_local:
            refs = [local, *refs]
        out, seen = [], set()
        for ref in refs:
            provider = ref.split("/")[0]
            if provider == "deepseek":
                ds = self.c.get("deepseek") or {}
                if not ds.get("enabled"):
                    notes.append(f"{ref}: skipped (DeepSeek is off in model_policy)")
                    continue
                if purpose not in ds.get("purposes", ["routine"]) or not _in_window(ds.get("off_peak")):
                    notes.append(f"{ref}: skipped (DeepSeek only for {ds.get('purposes', ['routine'])} in its off-peak window)")
                    continue
            elif not self.is_free(ref) and not self.c.get("paid_api_fallback", False):
                notes.append(f"{ref}: skipped (paid API; model_policy.paid_api_fallback is false)")
                continue
            t = self.tier(ref)
            off = t != want if want == "strong" else (t is None or RANK[t] > RANK[want])
            if provider in (self.c.get("tiers") or {}) and off:
                alt = self.pick(provider, want)
                notes.append(f"{ref} is {t or 'unclassified'}; {purpose} work uses the {want} class → {alt or 'skipped'}")
                if not alt:
                    continue
                ref, t = alt, want
            eff = self.effort(ref, t) if t else None
            if t == "strong" and self.c.get("efforts", {}).get(provider) and not eff:
                notes.append(f"{ref}: skipped (no effort at or below {self.c.get('strong_max_effort', 'medium')})")
                continue
            if ref not in seen:
                seen.add(ref)
                out.append((ref, eff, t or "free"))
        return out, notes

    def record(self, task_id: int | None, agent: str, info: dict) -> None:
        if self.mem and task_id:
            self.mem.step(task_id, agent or "office", "model", json.dumps(info, ensure_ascii=False)[:1500], info.get("model", ""))


def _in_window(window) -> bool:
    """window: {"start": "16:30", "end": "00:30", "tz": "UTC"}; no verified window means never."""
    if not window:
        return False
    from zoneinfo import ZoneInfo
    now = dt.datetime.now(ZoneInfo(window.get("tz", "UTC"))).strftime("%H:%M")
    a, b = window["start"], window["end"]
    return a <= now < b if a <= b else now >= a or now < b
