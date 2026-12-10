"""Every saved scenario in tests/scenarios replays with mock models and its own in-memory database."""
import json
import os
from pathlib import Path

import pytest

os.environ.setdefault("OFFICE_MOCK", "1")
os.environ.setdefault("OFFICE_NO_DOTENV", "1")

from office import secretary  # noqa: E402
from office.scenario import from_task, replay, save, scrub  # noqa: E402

FILES = sorted((Path(__file__).parent / "scenarios").glob("*.json"))


@pytest.mark.parametrize("path", FILES, ids=[p.stem for p in FILES])
def test_saved_scenario_replays(path):
    res = replay(json.loads(path.read_text(encoding="utf-8")))
    assert res["ok"], res["diffs"]


def test_greeting_scenario_fails_without_the_fix(monkeypatch):
    import re
    monkeypatch.setattr(secretary, "GREETING", re.compile(r"(?!x)x"))  # the old code had no greeting rule
    monkeypatch.setattr(secretary, "is_tr", lambda text: False)        # and answered every fallback in English
    res = replay(json.loads((Path(__file__).parent / "scenarios" / "greeting-tr.json").read_text()))
    assert not res["ok"] and any("language" in d or "starts" in d for d in res["diffs"])


def test_task_becomes_scenario_without_private_data(tmp_path, monkeypatch):
    from office.core import Office
    from office.memory import Memory
    import office.scenario as sc
    office = Office(memory=Memory(":memory:"), mock=True)
    ans = office.ask("merhaba, mail me at private.person@corp.test or +90 555 123 45 67")
    scn = from_task(office.memory, ans.task_id)
    assert "corp.test" not in json.dumps(scn) and "555" not in json.dumps(scn)
    monkeypatch.setattr(sc, "DIR", tmp_path)
    scn["name"] = "privacy-check"
    assert save(scn).endswith("privacy-check.json")
    with pytest.raises(FileExistsError):
        save(scn)
    assert scrub("key sk-abcdefghijkl") == "key [key]"
