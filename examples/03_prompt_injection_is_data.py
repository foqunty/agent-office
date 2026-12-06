"""Outside content is wrapped as data and flagged. Reads the synthetic WhatsApp chat that tries an injection.

    python examples/03_prompt_injection_is_data.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run from anywhere
for key in ("OFFICE_MOCK", "OFFICE_DEMO", "OFFICE_NO_DOTENV"):  # mock models, synthetic data, never read .env
    os.environ.setdefault(key, "1")
os.environ.setdefault("OFFICE_DB", ":memory:")

from office.core import Office  # noqa: E402
from office.tools import REGISTRY, ToolContext  # noqa: E402

office = Office()
ctx = ToolContext(memory=office.memory, router=office.router, cfg=office.cfg, agent="whatsapp")
print(REGISTRY["wa_read_chat"].run(ctx, {"chat": "Bilinmeyen-Numara"}))
