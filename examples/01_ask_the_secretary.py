"""Give the office one sentence and read the merged answer. Runs on mock models: no keys, no network.

    python examples/01_ask_the_secretary.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run from anywhere
for key in ("OFFICE_MOCK", "OFFICE_DEMO", "OFFICE_NO_DOTENV"):  # mock models, synthetic data, never read .env
    os.environ.setdefault(key, "1")
os.environ.setdefault("OFFICE_DB", ":memory:")

from office.core import Office  # noqa: E402

office = Office()
answer = office.ask("Perşembe günkü çakışmayı çöz ve Selin'e cevap taslağı hazırla")
print(f"status: {answer.status}  task #{answer.task_id}  agents: {', '.join(answer.agents)}")
print(answer.text)
