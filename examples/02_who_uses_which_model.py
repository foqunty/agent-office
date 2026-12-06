"""Print each agent's full model chain: primary, fallbacks and (unless private) the free chain.

    python examples/02_who_uses_which_model.py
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
for agent in office.cfg.agents.values():
    chain = office.router.full_chain(agent.chain, agent.private)
    tag = "private" if agent.private else "shared"
    print(f"{agent.name:<18} {tag:<8} {' -> '.join(chain[:4])}{' ...' if len(chain) > 4 else ''}")
