"""Hugging Face Scout: agent-specific tools go here (decorate with @tool, then list them in agent.yaml).

Shared tools this agent uses today: hf_search_models, hf_search_datasets, hf_search_spaces, hf_model_card, write_report, ask_colleague.
"""
from office.tools import S, tool  # noqa: F401
