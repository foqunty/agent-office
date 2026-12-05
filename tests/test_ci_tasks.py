"""20-task mock routing suite for CI (tests/ci_tasks.jsonl). Uses the deterministic keyword router."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

os.environ["OFFICE_MOCK"] = "1"
os.environ["OFFICE_NO_DOTENV"] = "1"  # never read .env (real keys / real Gmail) in tests
for _k in [k for k in os.environ if k.startswith(("GMAIL_", "INSTAGRAM_")) or k.endswith(("_API_KEY", "_TOKEN"))]:
    os.environ.pop(_k)

from office.core import Office  # noqa: E402
from office.memory import Memory  # noqa: E402

TASKS = [json.loads(line) for line in (Path(__file__).parent / "ci_tasks.jsonl").read_text(encoding="utf-8").splitlines()
         if line.strip()]
OFFICE = Office(memory=Memory(":memory:"), mock=True)


def test_has_20_tasks():
    assert len(TASKS) >= 20


@pytest.mark.parametrize("task", TASKS, ids=[t["id"] for t in TASKS])
def test_routing(task):
    ans = OFFICE.ask(task["metin"])
    exp = task["beklenen"]
    if exp == "needs_confirmation":
        assert ans.status == "needs_confirmation"
    elif exp == "needs_info":
        assert ans.status == "needs_info"
    else:
        assert set(exp) <= set(ans.agents), f"expected {exp}, got {ans.agents}"
