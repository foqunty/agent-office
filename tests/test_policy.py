"""Subscription model policy with fake CLIs: no real account, no quota, no network."""
from __future__ import annotations

import json
import os
import stat

import pytest

os.environ["OFFICE_MOCK"] = "1"
os.environ["OFFICE_NO_DOTENV"] = "1"

from office.config import load_config  # noqa: E402
from office.llm import AllModelsFailed, ModelRouter  # noqa: E402
from office.memory import Memory  # noqa: E402

FAKE = """#!/bin/sh
# fake subscription CLI: logs its argv, fails with a quota error when FAKE_QUOTA names it
echo "$(basename $0) $*" >> "$FAKE_LOG"
cat > /dev/null
case " $FAKE_QUOTA " in *" $(basename $0) "*) echo "429 usage limit reached" >&2; exit 1;; esac
if [ "$(basename $0)" = codex ]; then
  while [ $# -gt 0 ]; do [ "$1" = -o ] && echo '{"clarify": null, "steps": []}' > "$2"; shift; done
else
  echo '{"result": "ok", "usage": {"input_tokens": 10, "output_tokens": 2}}'
fi
"""


@pytest.fixture()
def fake(tmp_path, monkeypatch):
    for name in ("codex", "claude"):
        p = tmp_path / name
        p.write_text(FAKE)
        p.chmod(p.stat().st_mode | stat.S_IEXEC)
    log = tmp_path / "calls.log"
    log.write_text("")
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    monkeypatch.setenv("FAKE_LOG", str(log))
    monkeypatch.setenv("FAKE_QUOTA", "")
    for k in ("USE_CODEX_CLI", "USE_CLAUDE_CLI"):
        monkeypatch.setenv(k, "1")
    monkeypatch.setenv("USE_ANTIGRAVITY_CLI", "0")
    cfg = load_config()
    cfg.free_chain = []
    mem = Memory(":memory:")
    router = ModelRouter(cfg, mem, mock=False)
    router._ollama_alive = lambda: False
    return router, mem, log


def calls(log):
    return [line for line in log.read_text().splitlines() if line]


def strong_flag(line):
    return any(m in line for m in ("opus", "fable", "astra", "neon"))


MSG = [{"role": "system", "content": "fixed rules"}, {"role": "user", "content": "do it"}]
CHAIN = ["claude_cli/claude-opus-5-5", "codex/default"]


def test_routine_job_never_calls_a_strong_model(fake):
    router, mem, log = fake
    tid = mem.new_task("daily digest", "schedule")
    res = router.complete(CHAIN, MSG, purpose="routine", task_id=tid, agent="x")
    assert res.model == "claude_cli/haiku"
    assert not any(strong_flag(c) for c in calls(log))
    info = json.loads(next(s["detail"] for s in mem.steps(tid) if s["kind"] == "model"))
    assert info["tier"] == "light" and info["purpose"] == "routine"
    assert any("light class" in n for n in info["fallback"])


def test_quota_error_never_raises_the_class_or_reaches_a_paid_api(fake, monkeypatch):
    router, mem, log = fake
    monkeypatch.setenv("FAKE_QUOTA", "claude")
    tid = mem.new_task("refactor", "panel")
    res = router.complete(["claude_cli/sonnet", "deepseek/deepseek-chat", "codex/default"], MSG,
                          purpose="hard", task_id=tid)
    assert res.model == "codex/gpt-6.2-sol"   # same mid class on the other subscription
    assert "deepseek" not in " ".join(calls(log))
    assert not any(strong_flag(c) for c in calls(log))
    assert router.quota.get("claude_cli")
    monkeypatch.setenv("FAKE_QUOTA", "claude codex")
    router._down.clear()
    with pytest.raises(AllModelsFailed):
        router.complete(["claude_cli/sonnet", "codex/default"], MSG, purpose="hard")


def test_explicit_strong_stays_at_medium_and_within_the_limit(fake):
    router, mem, log = fake
    tid = mem.new_task("hard design", "panel")
    res = router.complete(["claude_cli/sonnet"], MSG, purpose="hard", strong=True, task_id=tid)
    assert res.model == "claude_cli/opus" and res.effort == "medium"
    assert "--effort medium" in calls(log)[-1]
    res = router.complete(["claude_cli/sonnet"], MSG, purpose="hard", strong=True, task_id=tid)
    assert res.model == "claude_cli/sonnet"   # per-task limit 1 -> back to the mid class
    for _ in range(3):
        router.complete(["codex/default"], MSG, purpose="hard", strong=True, task_id=mem.new_task("t", "panel"))
    assert sum(strong_flag(c) for c in calls(log)) == 3   # daily limit 3
    assert not any(e in c for c in calls(log) for e in ("high", "xhigh", "max", "ultra"))


def test_codex_effort_and_secretary_routing_use_the_light_class(fake):
    router, mem, log = fake
    res = router.complete(["codex/default"], MSG, purpose="route", json_mode=True)
    assert res.model == "codex/gpt-6-luna"
    assert 'model_reasoning_effort="low"' in calls(log)[-1]


def test_local_model_goes_first_only_when_listed_in_local_first():
    from office.policy import ModelPolicy
    cfg = load_config()
    off = ModelPolicy(cfg.raw["model_policy"])
    assert not off.plan(["codex/default"], "route")[0][0][0].startswith("ollama/")   # default: off
    pol = ModelPolicy({**cfg.raw["model_policy"], "local_first": ["classify", "route"]})
    route, _ = pol.plan(["codex/default"], "route")
    hard, _ = pol.plan(["codex/default"], "hard")
    assert route[0][0].startswith("ollama/") and not hard[0][0].startswith("ollama/")
