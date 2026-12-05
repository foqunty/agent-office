"""Hugging Face Hub public API: models, datasets, spaces, model cards."""
from __future__ import annotations

import os

from . import S, tool
from .web import http_get, http_json

API = "https://huggingface.co/api"


def _h() -> dict:
    return {"Authorization": f"Bearer {os.environ['HF_TOKEN']}"} if os.environ.get("HF_TOKEN") else {}


def _search(kind: str, query: str, limit: int, sort: str = "downloads"):
    data = http_json(f"{API}/{kind}", _h(), {"search": query, "sort": sort, "direction": -1, "limit": limit})
    out = []
    for d in data:
        out.append({"id": d.get("id"), "downloads": d.get("downloads"), "likes": d.get("likes"),
                    "task": d.get("pipeline_tag") or d.get("sdk"), "updated": (d.get("lastModified") or "")[:10],
                    "url": f"https://huggingface.co/{'' if kind == 'models' else kind + '/'}{d.get('id')}"})
    return out


@tool("hf_search_models", "Search Hugging Face models (most downloaded first).",
      {"query": S("e.g. 'turkish instruct'"), "limit": S("max", "integer")}, ["query"], untrusted=True)
def hf_search_models(ctx, query: str, limit: int = 8):
    return _search("models", query, limit)


@tool("hf_search_datasets", "Search Hugging Face datasets.", {"query": S("query"), "limit": S("max", "integer")},
      ["query"], untrusted=True)
def hf_search_datasets(ctx, query: str, limit: int = 8):
    return _search("datasets", query, limit)


@tool("hf_search_spaces", "Search Hugging Face Spaces (demo apps), most liked first.",
      {"query": S("query"), "limit": S("max", "integer")}, ["query"], untrusted=True)
def hf_search_spaces(ctx, query: str, limit: int = 8):
    return _search("spaces", query, limit, sort="likes")


@tool("hf_model_card", "Read a model card (README) from Hugging Face.", {"id": S("owner/model")}, ["id"],
      untrusted=True)
def hf_model_card(ctx, id: str):
    return http_get(f"https://huggingface.co/{id}/raw/main/README.md", _h())[:12000]
