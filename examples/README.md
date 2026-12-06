# Examples

Small, runnable scripts. All of them use mock models and synthetic data, so they need no API keys.

| Script | Shows |
|---|---|
| `01_ask_the_secretary.py` | One sentence in, the secretary plans, routes and merges the answer |
| `02_who_uses_which_model.py` | Each agent's model chain, and that private agents never get the free chain |
| `03_prompt_injection_is_data.py` | Outside text is wrapped as `<untrusted>` data and flagged |

Run from the repo root after `make setup`:

```bash
.venv/bin/python examples/01_ask_the_secretary.py
```
